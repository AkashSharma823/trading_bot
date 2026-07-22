"""Centralized logging configuration for the trading bot.

All API requests, responses, and errors are written to logs/trading_bot.log
via a rotating file handler, so nothing is lost between runs and the log
file doesn't grow unbounded.
"""
import logging
import os
from logging.handlers import RotatingFileHandler

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
LOG_FILE = os.path.join(LOG_DIR, "trading_bot.log")


def setup_logging(level: int = logging.INFO, console: bool = True) -> logging.Logger:
    """Configure the 'trading_bot' logger tree.

    Safe to call multiple times (e.g. once from cli.py and once from ui/app.py) —
    handlers are only attached once.
    """
    os.makedirs(LOG_DIR, exist_ok=True)

    logger = logging.getLogger("trading_bot")
    logger.setLevel(level)

    if logger.handlers:
        return logger  # already configured, avoid duplicate handlers

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=2_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    file_handler.setLevel(level)
    logger.addHandler(file_handler)

    if console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(fmt)
        # Keep stdout clean for CLI output; detailed request/response logs
        # still go to the file at INFO level.
        console_handler.setLevel(logging.WARNING)
        logger.addHandler(console_handler)

    return logger
