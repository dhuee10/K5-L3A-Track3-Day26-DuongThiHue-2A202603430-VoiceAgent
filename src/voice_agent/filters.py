"""Bộ lọc text giữa LLM và TTS.

Transcript live cho thấy qwen2.5 thỉnh thoảng chèn chữ Hán vào câu tiếng Việt
("hãy通知我一声..."). Prompt đã cấm nhưng không đủ, nên lọc chắc chắn trước khi TTS đọc.
"""

from __future__ import annotations

import re

from pipecat.frames.frames import Frame, LLMTextFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

# CJK Unified Ideographs (+ Extension A), dấu câu CJK, Hiragana/Katakana, dấu câu full-width.
_CJK = re.compile(r"[　-ヿ㐀-䶿一-鿿＀-･]+")


def strip_cjk(text: str) -> str:
    """Bỏ ký tự CJK; giữ nguyên tiếng Việt, số và dấu câu Latin."""
    return _CJK.sub("", text)


class CJKFilter(FrameProcessor):
    """Bỏ chữ CJK khỏi LLMTextFrame; frame chỉ toàn CJK thì bỏ hẳn."""

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMTextFrame):
            cleaned = strip_cjk(frame.text)
            if not cleaned.strip() and frame.text.strip():
                return
            frame.text = cleaned
        await self.push_frame(frame, direction)
