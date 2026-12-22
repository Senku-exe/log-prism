# Changelog

## [0.5.0] - 2026-12-23

### Added
- `head`, `levels`, `errors`, `unique`, `has-field`, `error-count`, and `warn-count` subcommands.
- `--format json` on `levels`, plus `--version` flag.

## [0.4.0] - 2026-12-22

### Added
- `log-prism fields <file>` listing unique JSON keys.
- `log-prism tail <file> [-n N]` showing latest records.
- `--format json` output on `top-errors`.

## [0.3.0] - 2026-12-22

### Added
- `--format markdown` output on `log-prism summary`.
- `log-prism count <file> [--level] [--contains]` command.
- `log-prism top-errors <file> [--limit N]` command.
- `CONTRIBUTING.md` and `SECURITY.md`.

## [0.2.0] - 2026-12-22

### Added
- `--max-error-rate` CI gate on `log-prism summary`.
- Composite GitHub Action (`action.yml`).

## [0.1.0] - 2026-12-22

### Added
- Initial zero-dependency JSONL/NDJSON log `filter` and `summary` CLI with `p50`/`p95`/`p99` latency percentiles.
