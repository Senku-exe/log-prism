"""Unit tests for log-prism."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from log_prism.cli import main
from log_prism.core import LogError, filter_records, load_jsonl, summarize_records

SAMPLE = ROOT / "examples" / "sample.jsonl"


class TestLogPrism(unittest.TestCase):
    def test_load_and_filter(self) -> None:
        records, skipped = load_jsonl(SAMPLE)
        self.assertEqual(skipped, 0)
        self.assertEqual(len(records), 4)
        errs = filter_records(records, level="error")
        self.assertEqual(len(errs), 1)
        self.assertIn("timeout", errs[0]["msg"])

    def test_summary_stats(self) -> None:
        records, skipped = load_jsonl(SAMPLE)
        summary = summarize_records(records, skipped_invalid=skipped)
        self.assertEqual(summary.error_count, 1)
        self.assertAlmostEqual(summary.error_rate, 0.25)
        assert summary.latency_stats is not None
        self.assertAlmostEqual(summary.latency_stats["max"], 240.0)

    def test_cli_summary_and_filter(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["summary", str(SAMPLE), "--format", "json"]), 0)
        data = json.loads(out.getvalue())
        self.assertEqual(data["total"], 4)

        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["filter", str(SAMPLE), "--contains", "upstream"]), 0)
        self.assertIn("retrying upstream", out.getvalue())

    def test_strict_invalid_json_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.jsonl"
            bad.write_text('{"ok": true}\nnot-json\n', encoding="utf-8")
            recs, skipped = load_jsonl(bad)
            self.assertEqual(len(recs), 1)
            self.assertEqual(skipped, 1)
            with self.assertRaises(LogError):
                load_jsonl(bad, strict=True)

    def test_summary_max_error_rate_gate(self) -> None:
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["summary", str(SAMPLE), "--max-error-rate", "0.5"]), 0)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["summary", str(SAMPLE), "--max-error-rate", "0.1"]), 1)

    def test_summary_markdown_format(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["summary", str(SAMPLE), "--format", "markdown"]), 0)
        self.assertIn("### log-prism summary", out.getvalue())
        self.assertIn("| `error` | 1 |", out.getvalue())

    def test_count_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["count", str(SAMPLE), "--level", "info"]), 0)
        self.assertEqual(out.getvalue().strip(), "2")

    def test_top_errors_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["top-errors", str(SAMPLE), "--limit", "5"]), 0)
        self.assertIn("timeout calling worker", out.getvalue())
        out_j = io.StringIO()
        with redirect_stdout(out_j):
            self.assertEqual(main(["top-errors", str(SAMPLE), "--format", "json"]), 0)
        self.assertEqual(json.loads(out_j.getvalue())[0]["count"], 1)

    def test_fields_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["fields", str(SAMPLE)]), 0)
        self.assertEqual(out.getvalue().strip().splitlines(), ["latency_ms", "level", "msg", "ts"])

    def test_tail_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["tail", str(SAMPLE), "-n", "2"]), 0)
        lines = out.getvalue().strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("timeout calling worker", lines[-1])

    def test_head_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["head", str(SAMPLE), "-n", "2"]), 0)
        lines = out.getvalue().strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("request ok", lines[0])

    def test_levels_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["levels", str(SAMPLE)]), 0)
        self.assertEqual(out.getvalue().strip().splitlines(), ["error", "info", "warn"])
        out_j = io.StringIO()
        with redirect_stdout(out_j):
            self.assertEqual(main(["levels", str(SAMPLE), "--format", "json"]), 0)
        self.assertEqual(json.loads(out_j.getvalue()), ["error", "info", "warn"])

    def test_errors_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["errors", str(SAMPLE)]), 0)
        lines = out.getvalue().strip().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("timeout calling worker", lines[0])

    def test_unique_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["unique", str(SAMPLE), "msg"]), 0)
        self.assertEqual(
            out.getvalue().strip().splitlines(),
            ["request ok", "retrying upstream", "timeout calling worker"],
        )

    def test_has_field_command(self) -> None:
        self.assertEqual(main(["has-field", str(SAMPLE), "latency_ms"]), 0)
        self.assertEqual(main(["has-field", str(SAMPLE), "no_such_field"]), 1)

    def test_error_count_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["error-count", str(SAMPLE)]), 0)
        self.assertEqual(out.getvalue().strip(), "1")

    def test_version_flag(self) -> None:
        out = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, redirect_stdout(out):
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("log-prism", out.getvalue())

    def test_warn_count_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["warn-count", str(SAMPLE)]), 0)
        self.assertEqual(out.getvalue().strip(), "1")


if __name__ == "__main__":
    unittest.main()
