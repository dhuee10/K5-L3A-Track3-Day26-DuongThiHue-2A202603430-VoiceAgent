from __future__ import annotations

from argparse import Namespace

from voice_agent.cli import cmd_latency
from voice_agent.transcript import calculate_latency, percentile


def test_calculate_latency_pairs_user_and_assistant():
    records = [
        {"ts": 10.0, "role": "user", "text": "độ trễ là gì"},
        {"ts": 10.7, "role": "assistant", "text": "Độ trễ là khoảng thời gian chờ."},
        {"ts": 12.0, "role": "user", "text": "STT là gì"},
        {"ts": 13.0, "role": "assistant", "text": "STT chuyển giọng nói thành chữ."},
    ]
    assert calculate_latency(records) == [0.7, 1.0]


def test_calculate_latency_ignores_greeting_and_barge_in_reset():
    records = [
        {"ts": 1.0, "role": "assistant", "greeting": True, "text": "Xin chào"},
        {"ts": 2.0, "role": "user", "text": "xin chào"},
        {"ts": 2.3, "role": "assistant", "text": "Xin chào bạn", "interrupted": True},
    ]
    assert calculate_latency(records) == [0.3]


def test_percentile_uses_observed_values():
    assert percentile([0.5, 0.8, 1.2, 1.5], 0.9) == 1.41


def test_latency_cli_has_no_results_without_transcript(tmp_path):
    assert cmd_latency(Namespace(paths=[str(tmp_path / "missing-*.jsonl")])) == 1


def test_latency_cli_reports_real_temporary_transcript(tmp_path, capsys):
    transcript = tmp_path / "transcript-test.jsonl"
    transcript.write_text(
        '{"ts":100.0,"role":"user","text":"độ trễ là gì"}\n'
        '{"ts":100.8,"role":"assistant","text":"Độ trễ là khoảng thời gian chờ"}\n',
        encoding="utf-8",
    )
    assert cmd_latency(Namespace(paths=[str(transcript)])) == 0
    output = capsys.readouterr().out
    assert "Cặp lượt đo: 1" in output
    assert "Latency trung bình: 0.800s" in output
    assert "Latency p90: 0.800s" in output
