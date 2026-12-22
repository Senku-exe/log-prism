"""log-prism: Zero-dependency JSONL/NDJSON log analyzer."""

from .core import LogError, LogSummary, filter_records, load_jsonl, percentile, summarize_records

__all__ = [
    "LogError",
    "LogSummary",
    "filter_records",
    "load_jsonl",
    "percentile",
    "summarize_records",
]
__version__ = "0.1.0"
