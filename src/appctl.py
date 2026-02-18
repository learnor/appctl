#!/usr/bin/env python3
"""Top-level entry script for appctl (symlink target for /usr/local/bin/appctl)."""
import sys
import os

# Add src/ to path so 'appctl' package is importable
_src = os.path.dirname(os.path.abspath(__file__))
if _src not in sys.path:
    sys.path.insert(0, _src)

from appctl.cli import main

if __name__ == "__main__":
    main()
