"""Allow invocation via `python -m log_prism`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
