"""Command-line interface for log-prism."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from . import __version__
from .core import LogError, filter_records, load_jsonl, summarize_records


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="log-prism",
        description="Zero-dependency JSONL/NDJSON structured log analyzer.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    flt = sub.add_parser("filter", help="Filter JSONL log lines by level or substring.")
    flt.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    flt.add_argument("--level", default=None, help="Match severity level (case-insensitive).")
    flt.add_argument("--contains", default=None, help="Case-insensitive substring match.")
    flt.add_argument("--strict", action="store_true", help="Fail on malformed JSON lines.")

    summ = sub.add_parser("summary", help="Summarize levels, error rate, and latency percentiles.")
    summ.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    summ.add_argument("--latency-field", default="latency_ms", help="Numeric latency field name.")
    summ.add_argument("--max-error-rate", type=float, default=None, help="Fail with exit 1 if error rate (0.0-1.0) exceeds threshold.")
    summ.add_argument("--format", choices=("text", "json", "markdown"), default="text", help="Output format.")
    summ.add_argument("--strict", action="store_true", help="Fail on malformed JSON lines.")

    cnt = sub.add_parser("count", help="Count matching log records quickly.")
    cnt.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    cnt.add_argument("--level", default=None, help="Match severity level (case-insensitive).")
    cnt.add_argument("--contains", default=None, help="Case-insensitive substring match.")

    top = sub.add_parser("top-errors", help="Group and rank the most frequent error messages.")
    top.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    top.add_argument("--limit", type=int, default=10, help="Maximum unique messages to display.")
    top.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")

    fld = sub.add_parser("fields", help="List unique field names present across JSONL records.")
    fld.add_argument("log_file", help="Path to JSONL/NDJSON log file.")

    tail_p = sub.add_parser("tail", help="Print the last N JSONL records.")
    tail_p.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    tail_p.add_argument("-n", "--lines", type=int, default=10, help="Number of trailing records.")

    head_p = sub.add_parser("head", help="Print the first N JSONL records.")
    head_p.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    head_p.add_argument("-n", "--lines", type=int, default=10, help="Number of leading records.")

    lvl_p = sub.add_parser("levels", help="List sorted unique log severity levels.")
    lvl_p.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    lvl_p.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")

    err_p = sub.add_parser("errors", help="Emit only error/fatal/critical JSONL records.")
    err_p.add_argument("log_file", help="Path to JSONL/NDJSON log file.")

    uniq_p = sub.add_parser("unique", help="List sorted unique string values for a JSON field.")
    uniq_p.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    uniq_p.add_argument("field", help="JSON field name.")

    hf_p = sub.add_parser("has-field", help="Exit 0 if a JSON field exists in any record, else 1.")
    hf_p.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    hf_p.add_argument("field", help="JSON field name to check.")

    ec_p = sub.add_parser("error-count", help="Print the count of error/fatal/critical records.")
    ec_p.add_argument("log_file", help="Path to JSONL/NDJSON log file.")

    wc_p = sub.add_parser("warn-count", help="Print the count of warn/warning records.")
    wc_p.add_argument("log_file", help="Path to JSONL/NDJSON log file.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "filter":
            records, _ = load_jsonl(args.log_file, strict=args.strict)
            matched = filter_records(records, level=args.level, contains=args.contains)
            for rec in matched:
                print(json.dumps(rec, sort_keys=True))
            return 0

        if args.command == "summary":
            records, skipped = load_jsonl(args.log_file, strict=args.strict)
            summary = summarize_records(records, skipped_invalid=skipped, latency_field=args.latency_field)
            if args.format == "json":
                print(json.dumps(summary.to_dict(), indent=2, sort_keys=True))
            elif args.format == "markdown":
                lines = [
                    "### log-prism summary",
                    "",
                    f"- **Records:** {summary.total} (skipped {summary.skipped_invalid})",
                    f"- **Error rate:** {summary.error_rate * 100:.2f}% ({summary.error_count}/{summary.total})",
                    "",
                    "| Level | Count |",
                    "| :--- | ---: |",
                ]
                for lvl, count in sorted(summary.levels.items()):
                    lines.append(f"| `{lvl}` | {count} |")
                if summary.latency_stats:
                    st = summary.latency_stats
                    lines.extend(
                        [
                            "",
                            f"**{summary.latency_field}:** p50=`{st['p50']:.2f}` p95=`{st['p95']:.2f}` p99=`{st['p99']:.2f}`",
                        ]
                    )
                print("\n".join(lines))
            else:
                print(f"log-prism summary: {summary.total} records (skipped {summary.skipped_invalid})")
                print(f"  error_rate : {summary.error_rate * 100:.2f}% ({summary.error_count}/{summary.total})")
                for lvl, count in sorted(summary.levels.items()):
                    print(f"  level.{lvl:<8}: {count}")
                if summary.latency_stats:
                    st = summary.latency_stats
                    print(
                        f"  {summary.latency_field}: p50={st['p50']:.2f} p95={st['p95']:.2f} "
                        f"p99={st['p99']:.2f} min={st['min']:.2f} max={st['max']:.2f}"
                    )
            if args.max_error_rate is not None and summary.error_rate > args.max_error_rate:
                return 1
            return 0

        if args.command == "count":
            records, _ = load_jsonl(args.log_file)
            matched = filter_records(records, level=args.level, contains=args.contains)
            print(len(matched))
            return 0

        if args.command == "top-errors":
            records, _ = load_jsonl(args.log_file)
            counts: dict[str, int] = {}
            for rec in records:
                lvl = str(rec.get("level", "")).lower()
                if lvl in ("error", "fatal", "critical"):
                    msg = str(rec.get("msg") or rec.get("message") or "(no message)")
                    counts[msg] = counts.get(msg, 0) + 1
            ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[: max(0, args.limit)]
            if args.format == "json":
                print(json.dumps([{"message": m, "count": n} for m, n in ranked], indent=2))
            else:
                for msg, n in ranked:
                    print(f"{n:>4}  {msg}")
            return 0

        if args.command == "fields":
            records, _ = load_jsonl(args.log_file)
            keys = sorted({k for rec in records for k in rec.keys()})
            for key in keys:
                print(key)
            return 0

        if args.command == "tail":
            records, _ = load_jsonl(args.log_file)
            n = max(0, args.lines)
            for rec in (records[-n:] if n else []):
                print(json.dumps(rec, sort_keys=True))
            return 0

        if args.command == "head":
            records, _ = load_jsonl(args.log_file)
            n = max(0, args.lines)
            for rec in records[:n]:
                print(json.dumps(rec, sort_keys=True))
            return 0

        if args.command == "levels":
            records, _ = load_jsonl(args.log_file)
            levels = sorted({str(rec.get("level", "unknown")).lower() for rec in records})
            if args.format == "json":
                print(json.dumps(levels, indent=2))
            else:
                for lvl in levels:
                    print(lvl)
            return 0

        if args.command == "errors":
            records, _ = load_jsonl(args.log_file)
            for rec in records:
                if str(rec.get("level", "")).lower() in ("error", "fatal", "critical"):
                    print(json.dumps(rec, sort_keys=True))
            return 0

        if args.command == "unique":
            records, _ = load_jsonl(args.log_file)
            values = sorted({str(rec[args.field]) for rec in records if args.field in rec})
            for val in values:
                print(val)
            return 0

        if args.command == "has-field":
            records, _ = load_jsonl(args.log_file)
            return 0 if any(args.field in rec for rec in records) else 1

        if args.command == "error-count":
            records, _ = load_jsonl(args.log_file)
            print(sum(1 for rec in records if str(rec.get("level", "")).lower() in ("error", "fatal", "critical")))
            return 0

        if args.command == "warn-count":
            records, _ = load_jsonl(args.log_file)
            print(sum(1 for rec in records if str(rec.get("level", "")).lower() in ("warn", "warning")))
            return 0
    except LogError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 2
