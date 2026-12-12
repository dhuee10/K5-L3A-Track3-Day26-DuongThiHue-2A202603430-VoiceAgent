"""Benchmark pipeline local STT -> LLM (+tool) -> TTS trên bộ câu eval.

Không cần micro: mỗi câu trong ``eval/questions.json`` được Piper đọc thành audio thật, rồi
audio đó đi qua Whisper, LLM (Ollama, có tool ``search_knowledge`` của dự án) và Piper. Mọi
thời gian đều đo bằng ``time.perf_counter`` trên máy chạy; không có số nào được nhập tay.

Giới hạn cần ghi rõ khi báo cáo: audio là giọng tổng hợp sạch, không phải giọng người qua
micro, nên độ chính xác STT ở đây là cận trên. Không đo VAD, WebRTC hay streaming: latency là
tổng tuần tự STT + LLM (đủ vòng gọi tool) + TTS câu đầu tiên.

Chạy (cần ``pip install -e ".[local-speech]"`` và Ollama đang chạy)::

    python scripts/bench_pipeline.py --stt base --llm qwen2.5-7b-16k:latest --out bench/a.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import time
import wave
from pathlib import Path

from openai import OpenAI

from voice_agent.config import load_config
from voice_agent.evaluation import load_cases
from voice_agent.grounding import decide, ground_messages, refusal_text
from voice_agent.knowledge import KnowledgeBase, normalize
from voice_agent.prompts import build_system_prompt
from voice_agent.tools import (
    GET_CURRENT_TIME,
    SEARCH_KNOWLEDGE,
    get_current_time,
    search_knowledge,
)

ROOT = Path(__file__).resolve().parents[1]
REFUSAL = re.compile(r"chưa có thông tin|không có thông tin|không thể cung cấp|không có dữ liệu")
CJK = re.compile(r"[㐀-鿿]")

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": SEARCH_KNOWLEDGE,
            "description": (
                "Tìm câu trả lời trong tài liệu nội bộ. Gọi tool này cho mọi câu hỏi kiến thức "
                "trước khi trả lời."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Câu hỏi của người dùng, viết lại ngắn gọn, đủ từ khoá.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": GET_CURRENT_TIME,
            "description": "Lấy thời gian hiện tại theo múi giờ Việt Nam.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]


def char_error_rate(ref: str, hyp: str) -> float:
    """CER trên chuỗi đã bỏ dấu/viết thường (Levenshtein ký tự / độ dài ref)."""
    a, b = normalize(ref), normalize(hyp)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] / max(len(a), 1)


def load_audio_16k(path: Path):
    """Đọc WAV mono int16 rồi resample tuyến tính về 16 kHz float32, như Pipecat đưa vào Whisper."""
    import numpy as np

    with wave.open(str(path), "rb") as wav:
        rate = wav.getframerate()
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16)
    audio = pcm.astype(np.float32) / 32768.0
    if rate == 16000:
        return audio
    n_out = int(len(audio) * 16000 / rate)
    return np.interp(np.linspace(0, len(audio) - 1, n_out), np.arange(len(audio)), audio).astype(
        np.float32
    )


def first_sentence(text: str) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text.strip(), maxsplit=1)
    return parts[0] if parts else text


def synth(voice, text: str, path: Path) -> float:
    start = time.perf_counter()
    with wave.open(str(path), "wb") as wav:
        voice.synthesize_wav(text, wav)
    return time.perf_counter() - start


def ask_llm(client, model, system, cfg, kb, question, max_tokens, auto_retrieve=False, gate=False):
    messages = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    calls: list[dict] = []
    if auto_retrieve:
        # Giống AutoRetrieve trong bot.py: tra cứu trước, gửi kết quả kèm lượt người dùng.
        result = search_knowledge(kb, cfg, question)
        calls.append({"name": "auto_retrieve", "args": {"query": question}, "result": result})
        if gate:
            decision = decide(kb, cfg, messages)
            if decision.refuse:
                return refusal_text(cfg), calls
            if decision.message is not None:
                messages.append(decision.message)
        else:
            extra = ground_messages(kb, cfg, messages)
            if extra is not None:
                messages.append(extra)
    for _ in range(3):
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOLS,
            temperature=cfg.llm_temperature,
            max_tokens=max_tokens,
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return msg.content or "", calls
        messages.append(msg.model_dump(exclude_none=True))
        for call in msg.tool_calls:
            args = json.loads(call.function.arguments or "{}")
            if call.function.name == SEARCH_KNOWLEDGE:
                result = search_knowledge(kb, cfg, str(args.get("query", "")))
            else:
                result = get_current_time()
            calls.append({"name": call.function.name, "args": args, "result": result})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
    return "", calls


def judge(case, answer: str, calls: list[dict]) -> bool:
    """Đúng khi: trong phạm vi -> tool trả về đúng mục và bot không từ chối;
    ngoài phạm vi -> bot từ chối và không lấy được mục nào từ tài liệu."""
    retrieved = {
        r["question"]
        for c in calls
        if c["name"] in (SEARCH_KNOWLEDGE, "auto_retrieve")
        for r in c["result"].get("results", [])
    }
    refused = bool(REFUSAL.search(answer.lower()))
    if case.expect is None:
        return refused
    return case.expect in retrieved and not refused and bool(answer.strip())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stt", default="base")
    ap.add_argument("--llm", default="qwen2.5-7b-16k:latest")
    ap.add_argument("--max-tokens", type=int, default=300)
    ap.add_argument("--audio-dir", type=Path, default=ROOT / "bench" / "audio")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--auto-retrieve", action="store_true")
    ap.add_argument(
        "--gate", action="store_true", help="Như bot: found=false thì từ chối, không gọi LLM"
    )
    args = ap.parse_args()

    from faster_whisper import WhisperModel
    from piper import PiperVoice

    cfg = load_config()
    kb = KnowledgeBase.from_file(ROOT / cfg.knowledge_path)
    cases = load_cases(ROOT / "eval" / "questions.json")
    if args.limit:
        cases = cases[: args.limit]
    voice = PiperVoice.load(
        str(Path.home() / ".cache" / "pipecat" / "piper" / f"{cfg.tts_voice}.onnx")
    )
    stt = WhisperModel(args.stt, device="cpu", compute_type="int8")
    client = OpenAI(base_url=cfg.llm_base_url or "http://localhost:11434/v1", api_key="ollama")
    system = build_system_prompt(cfg)
    args.audio_dir.mkdir(parents=True, exist_ok=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    # Làm nóng để lần đầu nạp model không tính vào latency.
    ask_llm(client, args.llm, system, cfg, kb, "xin chào", 20)

    rows = []
    for i, case in enumerate(cases):
        wav_in = args.audio_dir / f"q{i:02d}.wav"
        if not wav_in.exists():
            synth(voice, case.question, wav_in)

        audio = load_audio_16k(wav_in)
        t0 = time.perf_counter()
        segments, _ = stt.transcribe(audio, language=cfg.language, beam_size=1)
        heard = " ".join(s.text.strip() for s in segments).strip()
        t_stt = time.perf_counter() - t0

        # Live, transcript rỗng không tạo lượt mới: bot im lặng, tính là sai.
        answer, calls, t_llm = "", [], 0.0
        if heard:
            t0 = time.perf_counter()
            answer, calls = ask_llm(
                client,
                args.llm,
                system,
                cfg,
                kb,
                heard,
                args.max_tokens,
                args.auto_retrieve,
                args.gate,
            )
            t_llm = time.perf_counter() - t0

        t_tts = (
            synth(voice, first_sentence(answer), args.audio_dir / "_reply.wav") if answer else 0.0
        )

        hits = kb.search(heard, top_k=1, min_score=cfg.kb_min_score)
        row = {
            "i": i,
            "question": case.question,
            "expect": case.expect,
            "heard": heard,
            "cer": round(char_error_rate(case.question, heard), 3),
            "voice_retrieval_ok": (hits[0].entry.question if hits else None) == case.expect,
            "tool_calls": [c["name"] for c in calls],
            "answer": answer,
            "correct": judge(case, answer, calls),
            "cjk": bool(CJK.search(answer)),
            "t_stt": round(t_stt, 3),
            "t_llm": round(t_llm, 3),
            "t_tts_first": round(t_tts, 3),
            "t_total": round(t_stt + t_llm + t_tts, 3),
        }
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)

    args.out.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8"
    )
    answered = [r for r in rows if r["heard"]]
    totals = sorted(r["t_total"] for r in answered) or [0.0]
    p90 = totals[min(len(totals) - 1, round(0.9 * (len(totals) - 1)))]
    in_scope = [r for r in rows if r["expect"]]
    out_scope = [r for r in rows if not r["expect"]]
    print(
        f"\nSTT={args.stt} LLM={args.llm} max_tokens={args.max_tokens} "
        f"auto_retrieve={args.auto_retrieve} gate={args.gate} KB_TOP_K={cfg.kb_top_k} "
        f"n={len(rows)}\n"
        f"CER TB: {statistics.mean(r['cer'] for r in rows):.3f}\n"
        f"Retrieval trên câu STT nghe được: {sum(r['voice_retrieval_ok'] for r in rows)}"
        f"/{len(rows)}\n"
        f"Trả lời đúng (trong phạm vi): {sum(r['correct'] for r in in_scope)}/{len(in_scope)}\n"
        f"Từ chối đúng (ngoài phạm vi): {sum(r['correct'] for r in out_scope)}/{len(out_scope)}\n"
        f"Câu có chữ Hán: {sum(r['cjk'] for r in rows)}\n"
        f"STT rỗng (bot im lặng): {len(rows) - len(answered)}\n"
        f"Latency TB ({len(answered)} lượt có transcript): "
        f"STT {statistics.mean(r['t_stt'] for r in answered):.2f}s, "
        f"LLM {statistics.mean(r['t_llm'] for r in answered):.2f}s, "
        f"TTS câu đầu {statistics.mean(r['t_tts_first'] for r in answered):.2f}s, "
        f"tổng {statistics.mean(totals):.2f}s, p90 {p90:.2f}s"
    )


if __name__ == "__main__":
    main()
