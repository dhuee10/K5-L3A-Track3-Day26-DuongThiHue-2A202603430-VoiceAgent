import asyncio
import json

import pytest
from pipecat.frames.frames import LLMContextFrame, TTSSpeakFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from voice_agent.config import load_config
from voice_agent.grounding import (
    GROUNDING_PREFIX,
    AutoRetrieve,
    decide,
    ground_messages,
    message_text,
    needs_no_documents,
    pending_user_text,
)
from voice_agent.knowledge import KnowledgeBase, parse_markdown
from voice_agent.prompts import NOT_FOUND_REPLY

KB_TEXT = """# KB
## Transcript của mỗi phiên lưu ở đâu?
Transcript lưu trong thư mục logs dạng JSONL.

## Barge-in hay ngắt lời là gì?
Người dùng nói chen khi bot đang nói.
"""


def _payload(message):
    return json.loads(message["content"].split("\n", 1)[1])


def _kb_cfg(base_env):
    return KnowledgeBase(parse_markdown(KB_TEXT)), load_config(base_env)


def test_in_scope_turn_gets_matching_entry(base_env):
    kb, cfg = _kb_cfg(base_env)
    msg = ground_messages(kb, cfg, [{"role": "user", "content": "transcript được lưu ở đâu"}])
    assert msg["role"] == "system"
    assert msg["content"].startswith(GROUNDING_PREFIX)
    payload = _payload(msg)
    assert payload["found"] is True
    assert payload["results"][0]["question"] == "Transcript của mỗi phiên lưu ở đâu?"


def test_out_of_scope_turn_reports_not_found(base_env):
    kb, cfg = _kb_cfg(base_env)
    msg = ground_messages(kb, cfg, [{"role": "user", "content": "giá vàng hôm nay"}])
    assert "found=false" in msg["content"]
    assert _payload(msg)["results"] == []


def test_skips_when_last_message_is_not_user(base_env):
    kb, cfg = _kb_cfg(base_env)
    assert ground_messages(kb, cfg, []) is None
    assert ground_messages(kb, cfg, [{"role": "assistant", "content": "Xin chào"}]) is None
    assert ground_messages(kb, cfg, [{"role": "user", "content": "   "}]) is None


def test_message_text_handles_content_parts():
    msg = {
        "role": "user",
        "content": [{"type": "text", "text": "ngắt"}, {"type": "text", "text": "lời"}],
    }
    assert message_text(msg) == "ngắt lời"


def test_vad_fragments_are_joined_before_search(base_env):
    # VAD cắt một câu thành nhiều lượt user liên tiếp; tra cứu trên cả cụm.
    messages = [
        {"role": "assistant", "content": "Xin chào"},
        {"role": "user", "content": "chuyện cũ"},
        {"role": "assistant", "content": "..."},
        {"role": "user", "content": "transcript"},
        {"role": "user", "content": "được lưu ở đâu"},
    ]
    assert pending_user_text(messages) == "transcript được lưu ở đâu"
    kb, cfg = _kb_cfg(base_env)
    decision = decide(kb, cfg, messages)
    assert not decision.refuse
    assert _payload(decision.message)["results"][0]["question"].startswith("Transcript")


def test_out_of_scope_requests_from_demo_are_refused_without_llm(base_env):
    kb, cfg = _kb_cfg(base_env)
    for text in ("Hãy viết cho tôi lời bài hát nơi này có anh", "Cách quay màn hình máy tính"):
        assert decide(kb, cfg, [{"role": "user", "content": text}]).refuse, text


def test_small_talk_and_time_still_reach_llm(base_env):
    kb, cfg = _kb_cfg(base_env)
    for text in ("xin chào", "cảm ơn bạn nhé", "bây giờ là mấy giờ rồi"):
        decision = decide(kb, cfg, [{"role": "user", "content": text}])
        assert not decision.refuse, text
        assert decision.message is not None
    # Câu dài có chữ "chào" nhưng hỏi thứ ngoài tài liệu thì vẫn bị chặn.
    long_text = "xin chào hãy viết cho tôi một bài thơ thật dài về mùa thu Hà Nội"
    assert decide(kb, cfg, [{"role": "user", "content": long_text}]).refuse


def test_needs_no_documents():
    assert needs_no_documents("Mấy giờ rồi?")
    assert not needs_no_documents("giá vàng bây giờ bao nhiêu")


@pytest.fixture
def run_proc(base_env, monkeypatch):
    async def noop(self, frame, direction):
        return None

    monkeypatch.setattr(FrameProcessor, "process_frame", noop)
    kb, cfg = _kb_cfg(base_env)
    proc = AutoRetrieve(kb, cfg)
    pushed = []

    async def capture(f, direction=FrameDirection.DOWNSTREAM):
        pushed.append(f)

    proc.push_frame = capture

    def run(frame):
        asyncio.run(proc.process_frame(frame, FrameDirection.DOWNSTREAM))
        return pushed

    return run


def test_processor_adds_message_once(run_proc):
    context = LLMContext(messages=[{"role": "user", "content": "barge-in là gì"}])
    frame = LLMContextFrame(context=context)
    run_proc(frame)
    # Cùng frame đi qua lần nữa (vd: LLM chạy lại) thì không thêm trùng.
    pushed = run_proc(frame)

    messages = context.get_messages()
    assert len(messages) == 2
    assert _payload(messages[-1])["results"][0]["question"] == "Barge-in hay ngắt lời là gì?"
    assert pushed == [frame, frame]


def test_processor_speaks_refusal_instead_of_running_llm(run_proc):
    context = LLMContext(messages=[{"role": "user", "content": "viết lời bài hát nơi này có anh"}])
    pushed = run_proc(LLMContextFrame(context=context))
    assert len(pushed) == 1
    assert isinstance(pushed[0], TTSSpeakFrame)
    assert pushed[0].text.startswith(NOT_FOUND_REPLY["vi"])
    assert len(context.get_messages()) == 1


def test_processor_never_speaks_on_speculative_frame(run_proc):
    context = LLMContext(messages=[{"role": "user", "content": "giá vàng hôm nay"}])
    frame = LLMContextFrame(context=context, speculation=True)
    assert run_proc(frame) == [frame]
