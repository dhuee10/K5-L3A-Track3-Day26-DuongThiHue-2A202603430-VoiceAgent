from __future__ import annotations

from voice_agent.tools import (
    GET_CURRENT_TIME,
    get_current_time,
    make_current_time_handler,
)


def test_current_time_returns_valid_vietnam_timezone():
    result = get_current_time()
    assert result["timezone"] == "Asia/Ho_Chi_Minh"
    assert "T" in str(result["iso8601"])
    assert "ngày" in str(result["text"])


async def test_current_time_tool_handler_returns_current_result():
    captured = {}

    class Params:
        @staticmethod
        async def result_callback(result):
            captured.update(result)

    await make_current_time_handler()(Params())
    assert captured["timezone"] == "Asia/Ho_Chi_Minh"
    assert GET_CURRENT_TIME
