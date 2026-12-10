"""Allow running `python3 -m gloss_tools` directly."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
