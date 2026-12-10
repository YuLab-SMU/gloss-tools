"""Allow running `python3 -m gloss_mcp` directly."""

from .server import main

if __name__ == "__main__":
    raise SystemExit(main())
