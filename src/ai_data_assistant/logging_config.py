import json, logging
from datetime import datetime, timezone
from pathlib import Path

SENSITIVE_KEYS = ("api_key", "password", "secret", "token", "credential")

def redact(value):
    if isinstance(value, dict):
        return {k: "***" if any(s in k.lower() for s in SENSITIVE_KEYS) else redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value

class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {"timestamp": datetime.now(timezone.utc).isoformat(), "level": record.levelname,
                   "logger": record.name, "message": record.getMessage()}
        if hasattr(record, "context"):
            payload["context"] = redact(record.context)
        return json.dumps(payload, ensure_ascii=False, default=str)

def configure_logging(level="INFO", log_dir="logs"):
    directory = Path(log_dir); directory.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("ai_data_assistant")
    if any(isinstance(h, logging.FileHandler) for h in logger.handlers): return logger
    handler = logging.FileHandler(directory / "assistant.jsonl", encoding="utf-8")
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler); logger.setLevel(level.upper()); logger.propagate = False
    return logger
