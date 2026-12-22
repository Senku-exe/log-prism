# log-prism

**Zero-dependency JSONL/NDJSON structured log analyzer** built by [**Senku.exe**](https://github.com/Senku-exe).

Filter structured logs by severity or substring and compute error rates plus `p50` / `p95` / `p99` latency percentiles in CI or locally.

## Quick Start

```bash
pip install -e .
log-prism summary examples/sample.jsonl --format json
log-prism filter examples/sample.jsonl --level error
```

## License

MIT — see [LICENSE](LICENSE).
