"""Tự tra cứu knowledge base trước mỗi lượt LLM (auto-retrieve) và chặn câu ngoài phạm vi.

Benchmark ``scripts/bench_pipeline.py`` cho thấy qwen2.5 7B qua Ollama chỉ gọi tool
``search_knowledge`` 1/27 lần và tự bịa câu trả lời. Vì vậy hệ thống luôn tra cứu câu người
dùng vừa nói rồi gửi kết quả cho LLM dưới dạng system message.

Phiên quay demo cho thấy qwen2.5 3B vẫn bỏ qua ``found=false`` với yêu cầu kiểu "viết lời bài
hát", "cách quay màn hình". Vì vậy khi không tìm thấy gì trong tài liệu (và câu không phải chào
hỏi hay hỏi giờ), bot đọc câu từ chối cố định mà không gọi LLM: không thể bịa, và nhanh hơn.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from loguru import logger
from pipecat.frames.frames import Frame, LLMContextFrame, TTSSpeakFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from .config import AgentConfig
from .knowledge import KnowledgeBase, normalize
from .prompts import NOT_FOUND_REPLY
from .tools import search_knowledge

GROUNDING_PREFIX = "KẾT QUẢ TRA CỨU TÀI LIỆU cho câu người dùng vừa nói"

# Câu không cần tài liệu, vẫn để LLM xử lý (so khớp trên text đã bỏ dấu).
_TIME_PHRASES = ("may gio", "gio roi", "thoi gian hien tai", "ngay bao nhieu", "hom nay la ngay")
_SMALL_TALK_PHRASES = ("xin chao", "chao ban", "cam on", "tam biet", "alo", "hello")
_SMALL_TALK_MAX_WORDS = 6


@dataclass(frozen=True)
class Decision:
    """Kết quả xử lý một lượt: thêm ``message`` vào context, hoặc ``refuse`` không gọi LLM."""

    message: dict[str, str] | None = None
    refuse: bool = False


def message_text(message: Any) -> str:
    """Lấy text từ message OpenAI-style: content là chuỗi hoặc danh sách phần ``text``."""
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return ""


def pending_user_text(messages: list[Any]) -> str:
    """Ghép các lượt người dùng liên tiếp ở cuối context.

    VAD có thể cắt một câu thành nhiều lượt ("Mick Rove" / "Cô tạch" / "nào kết nối?"), nên
    tra cứu trên cả cụm thay vì chỉ mảnh cuối.
    """
    parts: list[str] = []
    for message in reversed(messages):
        if not isinstance(message, dict) or message.get("role") != "user":
            break
        parts.append(message_text(message).strip())
    return " ".join(p for p in reversed(parts) if p)


def needs_no_documents(text: str) -> bool:
    """Câu hỏi giờ hoặc chào hỏi/cảm ơn ngắn: để LLM trả lời, không bắt buộc có tài liệu."""
    norm = normalize(text)
    if any(p in norm for p in _TIME_PHRASES):
        return True
    return len(norm.split()) <= _SMALL_TALK_MAX_WORDS and any(
        p in norm for p in _SMALL_TALK_PHRASES
    )


def grounding_message(result: dict[str, Any]) -> dict[str, str]:
    return {
        "role": "system",
        "content": (
            f"{GROUNDING_PREFIX} (found={str(result['found']).lower()}). "
            "Chỉ trả lời bằng thông tin trong results; nếu found=false thì từ chối theo quy tắc.\n"
            + json.dumps(result, ensure_ascii=False)
        ),
    }


def decide(kb: KnowledgeBase, cfg: AgentConfig, messages: list[Any]) -> Decision:
    text = pending_user_text(messages)
    if not text:
        return Decision()
    result = search_knowledge(kb, cfg, text)
    if not result["found"] and not needs_no_documents(text):
        return Decision(refuse=True)
    return Decision(message=grounding_message(result))


def ground_messages(kb: KnowledgeBase, cfg: AgentConfig, messages: list[Any]) -> dict | None:
    """Message tra cứu cần thêm vào context (không xét việc chặn); dùng cho benchmark/test."""
    text = pending_user_text(messages)
    return grounding_message(search_knowledge(kb, cfg, text)) if text else None


def refusal_text(cfg: AgentConfig) -> str:
    reply = NOT_FOUND_REPLY.get(cfg.language, NOT_FOUND_REPLY["en"])
    if cfg.language == "vi":
        return f"{reply} Bạn có thể hỏi mình về voice agent, STT, TTS hoặc độ trễ."
    return reply


class AutoRetrieve(FrameProcessor):
    """Đặt giữa user aggregator và LLM.

    Tìm thấy tài liệu (hoặc câu chào hỏi/hỏi giờ): thêm kết quả tra cứu vào context rồi cho LLM
    chạy. Không tìm thấy: bỏ lượt LLM, đọc câu từ chối cố định.
    """

    def __init__(self, kb: KnowledgeBase, cfg: AgentConfig, **kwargs):
        super().__init__(**kwargs)
        self._kb = kb
        self._cfg = cfg

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame):
            messages = frame.context.get_messages()
            decision = decide(self._kb, self._cfg, messages)
            # Frame speculation chạy trên context tạm trước khi lượt người dùng được chốt:
            # không được nói gì ở đây, chỉ thêm kết quả tra cứu.
            if getattr(frame, "speculation", False) and decision.refuse:
                decision = Decision(message=ground_messages(self._kb, self._cfg, messages))
            if decision.refuse:
                logger.info("auto_retrieve found=false -> từ chối, không gọi LLM")
                await self.push_frame(TTSSpeakFrame(refusal_text(self._cfg)), direction)
                return
            if decision.message is not None:
                frame.context.add_message(decision.message)
        await self.push_frame(frame, direction)
