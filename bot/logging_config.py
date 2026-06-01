"""Logging configuration for the trading bot.

Sets up dual logging: console (INFO) and rotating file (DEBUG).
"""

import logging
import os
from logging.handlers import RotatingFileHandler

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
LOG_FILE = os.path.join(LOG_DIR, "trading_bot.log")

# Formats
FILE_FORMAT = "[%(asctime)s] [%(levelname)-8s] [%(name)-20s] %(message)s"
CONSOLE_FORMAT = "[%(levelname)-8s] %(message)s"


def setup_logging() -> None:
    """Initialize the root logger with console and file handlers."""
    os.makedirs(LOG_DIR, exist_ok=True)

    root_logger = logging.getLogger()

    # Avoid adding duplicate handlers on repeated calls
    if root_logger.handlers:
        return

    root_logger.setLevel(logging.DEBUG)

    # --- Rotating file handler (DEBUG level, captures everything) ---
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(FILE_FORMAT))
    root_logger.addHandler(file_handler)

    # --- Console handler (INFO level, concise) ---
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter(CONSOLE_FORMAT))
    root_logger.addHandler(console_handler)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
