"""JSON logs with secrets masked."""
import json
import logging
import re

SECRET = re.compile(r"(?i)(password|api[_-]?key|authorization|token|secret)(\"?\s*[:=]\s*\"?)[^\s\",}]+")
FIELDS = ("path", "workflow_id", "agent", "task_key", "model", "latency_ms", "status")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        out = {"time": self.formatTime(record), "level": record.levelname, "logger": record.name,
               "message": record.getMessage()}
        out.update({f: getattr(record, f) for f in FIELDS if hasattr(record, f)})
        if record.exc_info:
            out["exception"] = self.formatException(record.exc_info)
        return SECRET.sub(r"\1\2***", json.dumps(out))


def setup_logging():
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
