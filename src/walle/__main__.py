"""``python -m walle`` entrypoint. See ``README.md`` in this package for module layout."""

from __future__ import annotations

import sys

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
