"""Ghi transcript hội thoại ra JSONL — dùng để đánh giá (docs/EVALUATION.md)."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .config import PROJECT_ROOT

LOG_DIR = PROJECT_ROOT / "logs"


class TranscriptLogger:
    """Mỗi dòng: {"ts", "session", "role", "text", ...extra}. Không ghi audio, không ghi key."""

    def __init__(self, session_id: str, log_dir: Path = LOG_DIR):
        self.session_id = session_id
        log_dir.mkdir(parents=True, exist_ok=True)
        self.path = log_dir / f"transcript-{session_id}.jsonl"

    def write(self, role: str, text: str | None, **extra: object) -> None:
        if not text:
            return
        record = {
            "ts": round(time.time(), 3),
            "session": self.session_id,
            "role": role,
            "text": text,
            **extra,
        }
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_transcript(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def calculate_latency(records: list[dict]) -> list[float]:
    """Khoảng thời gian từ lượt người dùng kết thúc đến phản hồi bot đầu tiên."""
    latencies: list[float] = []
    waiting_ts: float | None = None
    for record in records:
        if record.get("role") == "user":
            waiting_ts = float(record["ts"])
            continue
        if (
            record.get("role") == "assistant"
            and not record.get("greeting")
            and waiting_ts is not None
        ):
            assistant_ts = float(record["ts"])
            if assistant_ts >= waiting_ts:
                latencies.append(round(assistant_ts - waiting_ts, 3))
            waiting_ts = None
    return latencies


def percentile(values: list[float], percentile_value: float) -> float:
    """PERCENTILE_CONT tuyến tính, dùng để báo p90 mà không phụ thuộc API bên ngoài."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = (len(ordered) - 1) * percentile_value
    lower = int(rank)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = rank - lower
    return round(ordered[lower] + (ordered[upper] - ordered[lower]) * fraction, 3)
