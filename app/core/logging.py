import logging
from contextvars import ContextVar

from app.core.config import Settings

request_id_var: ContextVar[str] = ContextVar("request_id", default = "-")

class RequestIDFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
       record.request_id = request_id_var.get()
       return True

def setup_logging(settings: Settings) -> None:
    handler = logging.StreamHandler()
    handler.addFilter(RequestIDFilter())
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s"
    ))    
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(settings.log_level.upper())

    