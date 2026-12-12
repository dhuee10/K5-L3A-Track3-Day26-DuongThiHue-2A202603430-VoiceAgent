"""Tự tra cứu knowledge base trước mỗi lượt LLM (auto-retrieve).

Benchmark ``scripts/bench_pipeline.py`` cho thấy qwen2.5 7B qua Ollama chỉ gọi tool
``search_knowledge`` 1/27 lần và tự bịa câu trả lời. Vì vậy hệ thống luôn tra cứu câu người
dùng vừa nói rồi gửi kết quả cho LLM dưới dạng system message, không phụ thuộc vào việc LLM có
chịu gọi tool hay không. Tool vẫn được đăng ký để LLM có thể tra lại với từ khoá khác.
"""

from __future__ import annotations

import json
from typing import Any

from pipecat.frames.frames import Frame, LLMContextFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from .config import AgentConfig
from .knowledge import KnowledgeBase
from .tools import search_knowledge

GROUNDING_PREFIX = "KẾT QUẢ TRA CỨU TÀI LIỆU cho câu người dùng vừa nói"


def message_text(message: Any) -> str:
    """Lấy text từ message OpenAI-style: content là chuỗi hoặc danh sách phần ``text``."""
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return ""


def grounding_message(kb: KnowledgeBase, cfg: AgentConfig, user_text: str) -> dict[str, str]:
    result = search_knowledge(kb, cfg, user_text)
    return {
        "role": "system",
        "content": (
            f"{GROUNDING_PREFIX} (found={str(result['found']).lower()}). "
            "Chỉ trả lời bằng thông tin trong results; nếu found=false thì từ chối theo quy tắc.\n"
            + json.dumps(result, ensure_ascii=False)
        ),
    }


def ground_messages(kb: KnowledgeBase, cfg: AgentConfig, messages: list[Any]) -> dict | None:
    """Trả về message cần thêm nếu message cuối là lượt người dùng có nội dung, ngược lại None."""
    if not messages:
        return None
    last = messages[-1]
    if not isinstance(last, dict) or last.get("role") != "user":
        return None
    text = message_text(last).strip()
    if not text:
        return None
    return grounding_message(kb, cfg, text)


class AutoRetrieve(FrameProcessor):
    """Đặt giữa user aggregator và LLM: thêm kết quả tra cứu vào context trước khi LLM chạy."""

    def __init__(self, kb: KnowledgeBase, cfg: AgentConfig, **kwargs):
        super().__init__(**kwargs)
        self._kb = kb
        self._cfg = cfg

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame):
            extra = ground_messages(self._kb, self._cfg, frame.context.get_messages())
            if extra is not None:
                frame.context.add_message(extra)
        await self.push_frame(frame, direction)
