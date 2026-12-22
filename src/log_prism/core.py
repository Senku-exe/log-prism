"""Core JSONL loading, filtering, and latency/error aggregation."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


class LogError(ValueError):
    """Raised when a JSONL log file cannot be read or parsed."""


@dataclass(frozen=True)
class LogSummary:
    """Aggregate summary computed over structured JSON log records."""

    total: int
    skipped_invalid: int
    levels: dict[str, int]
    error_count: int
    error_rate: float
    latency_field: str | None
    latency_stats: dict[str, float] | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "skipped_invalid": self.skipped_invalid,
            "levels": dict(sorted(self.levels.items())),
            "error_count": self.error_count,
            "error_rate": self.error_rate,
            "latency_field": self.latency_field,
            "latency_stats": self.latency_stats,
        }


def percentile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        raise LogError("Cannot compute percentile of empty sequence.")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_values[lo]
    w = pos - lo
    return sorted_values[lo] * (1.0 - w) + sorted_values[hi] * w


def load_jsonl(path: str | Path, *, strict: bool = False) -> tuple[list[dict[str, Any]], int]:
    """Load JSON object lines from a JSONL/NDJSON file."""
    file_path = Path(path)
    if not file_path.exists():
        raise LogError(f"Log file not found: {file_path}")
    records: list[dict[str, Any]] = []
    skipped = 0
    for line_no, raw_line in enumerate(file_path.read_text(encoding="utf-8").splitlines(), start=1):
        text = raw_line.strip()
        if not text:
            continue
        try:
            obj = json.loads(text)
        except json.JSONDecodeError as exc:
            if strict:
                raise LogError(f"{file_path}:{line_no}: invalid JSON ({exc}).") from exc
            skipped += 1
            continue
        if not isinstance(obj, dict):
            if strict:
                raise LogError(f"{file_path}:{line_no}: expected JSON object.")
            skipped += 1
            continue
        records.append(obj)
    return records, skipped


def filter_records(
    records: Iterable[dict[str, Any]],
    *,
    level: str | None = None,
    contains: str | None = None,
) -> list[dict[str, Any]]:
    """Filter log records by severity level and substring match."""
    target_level = level.lower() if level else None
    needle = contains.lower() if contains else None
    matched: list[dict[str, Any]] = []
    for rec in records:
        if target_level is not None:
            rec_level = str(rec.get("level", "")).lower()
            if rec_level != target_level:
                continue
        if needle is not None:
            haystack = json.dumps(rec, ensure_ascii=False).lower()
            if needle not in haystack:
                continue
        matched.append(rec)
    return matched


def summarize_records(
    records: list[dict[str, Any]],
    *,
    skipped_invalid: int = 0,
    latency_field: str | None = "latency_ms",
) -> LogSummary:
    """Compute level distribution, error rate, and optional latency percentiles."""
    levels: dict[str, int] = {}
    error_count = 0
    latencies: list[float] = []

    for rec in records:
        lvl = str(rec.get("level", "unknown")).lower()
        levels[lvl] = levels.get(lvl, 0) + 1
        if lvl in ("error", "fatal", "critical"):
            error_count += 1
        if latency_field and latency_field in rec:
            val = rec[latency_field]
            if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
                latencies.append(float(val))

    total = len(records)
    error_rate = (error_count / total) if total else 0.0
    latency_stats: dict[str, float] | None = None
    if latencies:
        ordered = sorted(latencies)
        latency_stats = {
            "count": float(len(ordered)),
            "p50": percentile(ordered, 0.50),
            "p95": percentile(ordered, 0.95),
            "p99": percentile(ordered, 0.99),
            "min": ordered[0],
            "max": ordered[-1],
        }

    return LogSummary(
        total=total,
        skipped_invalid=skipped_invalid,
        levels=levels,
        error_count=error_count,
        error_rate=error_rate,
        latency_field=latency_field if latencies else None,
        latency_stats=latency_stats,
    )
