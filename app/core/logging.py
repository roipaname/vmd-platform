import logging
import sys
from contextvars import ContextVar

from loguru import logger

correlation_id: ContextVar[str] = ContextVar("correlation_id", default="-")


class InterceptHandler(logging.Handler):
    """Route stdlib logging (uvicorn, sqlalchemy, anthropic) into Loguru."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level: str | int = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno
        frame, depth = logging.currentframe(), 2
        while frame and frame.f_code.co_filename == logging.__file__:
            frame, depth = frame.f_back, depth + 1
        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


def _add_correlation_id(record: dict) -> None:
    record["extra"].setdefault("correlation_id", correlation_id.get())


def configure_logging(level: str = "INFO", json_logs: bool = True) -> None:
    logger.remove()
    logger.configure(patcher=_add_correlation_id)
    if json_logs:
        logger.add(sys.stdout, level=level, serialize=True, enqueue=True)
    else:
        logger.add(
            sys.stdout,
            level=level,
            colorize=True,
            format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | "
            "<cyan>{extra[correlation_id]}</cyan> | {message} | {extra}",
        )
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers = []  # let messages propagate to root once
    logging.getLogger("uvicorn.access").disabled = True  # our middleware logs requests already
