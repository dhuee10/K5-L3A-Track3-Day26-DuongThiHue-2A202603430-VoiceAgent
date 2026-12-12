import asyncio
import json

from pipecat.frames.frames import LLMContextFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from voice_agent.config import load_config
from voice_agent.grounding import GROUNDING_PREFIX, AutoRetrieve, ground_messages, message_text
from voice_agent.knowledge import KnowledgeBase, parse_markdown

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


def test_processor_adds_message_once(base_env, monkeypatch):
    async def noop(self, frame, direction):
        return None

    monkeypatch.setattr(FrameProcessor, "process_frame", noop)
    kb, cfg = _kb_cfg(base_env)
    proc = AutoRetrieve(kb, cfg)
    pushed = []

    async def capture(f, direction=FrameDirection.DOWNSTREAM):
        pushed.append(f)

    proc.push_frame = capture
    context = LLMContext(messages=[{"role": "user", "content": "barge-in là gì"}])
    frame = LLMContextFrame(context=context)
    asyncio.run(proc.process_frame(frame, FrameDirection.DOWNSTREAM))
    # Cùng frame đi qua lần nữa (vd: LLM chạy lại) thì không thêm trùng.
    asyncio.run(proc.process_frame(frame, FrameDirection.DOWNSTREAM))

    messages = context.get_messages()
    assert len(messages) == 2
    assert _payload(messages[-1])["results"][0]["question"] == "Barge-in hay ngắt lời là gì?"
    assert pushed == [frame, frame]
