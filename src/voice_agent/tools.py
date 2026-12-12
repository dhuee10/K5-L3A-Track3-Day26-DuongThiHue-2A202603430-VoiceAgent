"""Tool (function calling) mà LLM được phép gọi.

Logic tool viết thuần Python (``search_knowledge``) để test offline; phần adapter
cho Pipecat (``knowledge_tool_schema`` + ``make_knowledge_handler``) chỉ là lớp mỏng.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from loguru import logger

from .config import AgentConfig
from .knowledge import KnowledgeBase

SEARCH_KNOWLEDGE = "search_knowledge"
GET_CURRENT_TIME = "get_current_time"


def get_current_time() -> dict[str, Any]:
    """Trả thời gian hệ thống tại múi giờ Việt Nam; không dùng dữ liệu giả."""
    now = datetime.now(timezone(timedelta(hours=7)))
    return {
        "timezone": "Asia/Ho_Chi_Minh",
        "iso8601": now.isoformat(timespec="seconds"),
        "text": now.strftime("%H giờ %M phút ngày %d/%m/%Y"),
    }


def search_knowledge(kb: KnowledgeBase, cfg: AgentConfig, query: str) -> dict[str, Any]:
    """Kết quả trả cho LLM. Luôn có ``found``; khi found=false không có dữ liệu để bịa."""
    query = (query or "").strip()
    if not query:
        return {"found": False, "reason": "empty_query", "results": []}
    hits = kb.search(query, top_k=cfg.kb_top_k, min_score=cfg.kb_min_score)
    return {
        "found": bool(hits),
        "query": query,
        "results": [h.as_dict() for h in hits],
    }


def knowledge_tool_schema():
    from pipecat.adapters.llm.schemas.function_schema import FunctionSchema

    return FunctionSchema(
        name=SEARCH_KNOWLEDGE,
        description=(
            "Tìm câu trả lời trong tài liệu nội bộ. Gọi tool này cho mọi câu hỏi kiến thức "
            "trước khi trả lời."
        ),
        properties={
            "query": {
                "type": "string",
                "description": "Câu hỏi của người dùng, viết lại ngắn gọn, đủ từ khoá.",
            }
        },
        required=["query"],
    )


def make_knowledge_handler(kb: KnowledgeBase, cfg: AgentConfig):
    async def handler(params) -> None:
        query = str(params.arguments.get("query", ""))
        result = search_knowledge(kb, cfg, query)
        logger.info(
            "tool={} query={!r} found={} top_score={}",
            SEARCH_KNOWLEDGE,
            query,
            result["found"],
            result["results"][0]["score"] if result["results"] else None,
        )
        await params.result_callback(result)

    return handler


def current_time_tool_schema():
    from pipecat.adapters.llm.schemas.function_schema import FunctionSchema

    return FunctionSchema(
        name=GET_CURRENT_TIME,
        description="Lấy thời gian hiện tại theo múi giờ Việt Nam.",
        properties={},
        required=[],
    )


def make_current_time_handler():
    async def handler(params) -> None:
        result = get_current_time()
        logger.info("tool={} result={!r}", GET_CURRENT_TIME, result)
        await params.result_callback(result)

    return handler
