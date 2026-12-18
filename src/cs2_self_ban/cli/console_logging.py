import logging
import sys


def configure_console_logging() -> None:
    """Show this app's progress as plain lines and silence steamio's own logging."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    app_logger = logging.getLogger("cs2_self_ban")
    app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = False
    logging.getLogger("steam").setLevel(logging.CRITICAL)
