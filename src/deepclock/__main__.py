"""Allow `python -m deepclock` as well as the `deepclock` command."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
