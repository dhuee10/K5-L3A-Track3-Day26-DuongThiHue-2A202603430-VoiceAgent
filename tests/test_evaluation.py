from __future__ import annotations

import json

import pytest

from voice_agent.cli import EVAL_PATH, MIN_EVAL_ACCURACY
from voice_agent.config import load_config
from voice_agent.evaluation import accuracy, load_cases, run_eval
from voice_agent.knowledge import KnowledgeBase

from .conftest import ROOT


def test_eval_file_rejects_missing_expect(tmp_path):
    path = tmp_path / "q.json"
    path.write_text(json.dumps([{"question": "abc"}]), encoding="utf-8")
    with pytest.raises(ValueError, match="expect"):
        load_cases(path)


def test_project_eval_set_meets_accuracy(base_env):
    """Khi đổi knowledge base, phải cập nhật eval/questions.json cho khớp."""
    env = {**base_env, "KNOWLEDGE_PATH": str(ROOT / "knowledge" / "faq.md")}
    cfg = load_config(env)
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    cases = load_cases(EVAL_PATH)
    headings = {e.question for e in kb.entries}
    unknown = [c.expect for c in cases if c.expect is not None and c.expect not in headings]
    assert not unknown, f"expect không khớp heading nào trong KB: {unknown}"
    assert any(c.expect is None for c in cases), "Cần ít nhất một câu ngoài phạm vi"
    results = run_eval(kb, cfg, cases)
    failed = [(r.case.question, r.got) for r in results if not r.passed]
    assert accuracy(results) >= MIN_EVAL_ACCURACY, f"Sai: {failed}"


def test_project_submission_sizes_and_out_of_scope(base_env):
    env = {**base_env, "KNOWLEDGE_PATH": str(ROOT / "knowledge" / "faq.md")}
    cfg = load_config(env)
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    cases = load_cases(EVAL_PATH)
    assert len(kb) >= 15
    assert len(cases) >= 15
    assert sum(c.expect is None for c in cases) >= 3


def test_example_submission_stays_correct(base_env):
    """Bài mẫu trong docs/examples phải luôn đúng với code hiện tại."""
    examples = ROOT / "docs" / "examples"
    cfg = load_config({**base_env, "KNOWLEDGE_PATH": str(examples / "faq.example.md")})
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    cases = load_cases(examples / "questions.example.json")
    assert len(kb) >= 15 and len(cases) >= 15
    assert sum(c.expect is None for c in cases) >= 3
    assert accuracy(run_eval(kb, cfg, cases)) == 1.0
    for doc in ("ARCHITECTURE.example.md", "EVALUATION.example.md"):
        assert "TODO" not in (examples / doc).read_text(encoding="utf-8")
