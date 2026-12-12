import asyncio

import pytest
from pipecat.frames.frames import LLMTextFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from voice_agent.filters import CJKFilter, strip_cjk


def test_strip_cjk_removes_chinese_seen_in_live_transcript():
    # Câu thật trong phiên live c02a424c.
    raw = "Được rồi, nếu bạn có thêm câu hỏi, hãy通知我一声当您准备好后，我将删除这条消息。"
    assert strip_cjk(raw) == "Được rồi, nếu bạn có thêm câu hỏi, hãy"


def test_strip_cjk_keeps_vietnamese_and_numbers():
    text = "Độ trễ đo bằng TTFB, khoảng 0.8 giây ở bước LLM."
    assert strip_cjk(text) == text


@pytest.fixture
def run_filter(monkeypatch):
    async def noop(self, frame, direction):
        return None

    # Bỏ qua kiểm tra vòng đời StartFrame của FrameProcessor gốc; chỉ test logic lọc.
    monkeypatch.setattr(FrameProcessor, "process_frame", noop)

    def run(frame):
        pushed = []
        proc = CJKFilter()

        async def capture(f, direction=FrameDirection.DOWNSTREAM):
            pushed.append(f)

        proc.push_frame = capture
        asyncio.run(proc.process_frame(frame, FrameDirection.DOWNSTREAM))
        return pushed

    return run


def test_filter_cleans_mixed_frame(run_filter):
    pushed = run_filter(LLMTextFrame("Chào bạn! Bạn cần giúp gì今天是星期几？"))
    assert [f.text for f in pushed] == ["Chào bạn! Bạn cần giúp gì"]


def test_filter_drops_cjk_only_frame(run_filter):
    assert run_filter(LLMTextFrame("今天是星期几")) == []


def test_filter_keeps_whitespace_token(run_filter):
    # LLM stream có token chỉ là khoảng trắng; không được làm rơi.
    assert [f.text for f in run_filter(LLMTextFrame(" "))] == [" "]
