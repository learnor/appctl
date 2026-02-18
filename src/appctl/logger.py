"""Logging setup: rotating file log + console output."""
import logging
import logging.handlers
import os
from pathlib import Path


_logger = logging.getLogger("appctl")
_configured = False


def setup(log_file: str = "", log_level: str = "INFO", verbose: bool = False):
    global _configured
    if _configured:
        return
    _configured = True

    level = logging.DEBUG if verbose else getattr(logging, log_level.upper(), logging.INFO)
    _logger.setLevel(level)

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG if verbose else logging.WARNING)
    ch.setFormatter(fmt)
    _logger.addHandler(ch)

    # File handler (rotating, 1 MB × 5 backups)
    if log_file:
        log_path = Path(os.path.expanduser(log_file))
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.handlers.RotatingFileHandler(
            log_path, maxBytes=1_048_576, backupCount=5, encoding="utf-8"
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        _logger.addHandler(fh)


def get_logger() -> logging.Logger:
    return _logger
