import math
import re
import unicodedata
from datetime import date
from html import unescape
from typing import get_args
from urllib.parse import urlsplit
from .models import DigestEvent, EventType

ORDER = get_args(EventType)


def text(value, limit):
    if not isinstance(value, str):
        return ""
    value = re.sub(r"<[^>]*>", "", unescape(value))
    value = "".join(c for c in value if not unicodedata.category(c).startswith("C"))
    value = value.replace("MACHINE_READABLE", "").replace("`", "").strip()
    if re.search(r"ignore.*instructions|system prompt|忽略.*指令|javascript:|data:", value, re.I):
        return ""
    return value[:limit]


def valid_url(value):
    if not isinstance(value, str) or re.search(r'[\s\\<>"`\x00-\x1f]|MACHINE_READABLE', value):
        return False
    try:
        u = urlsplit(value)
        return bool(u.hostname and u.scheme in ("http", "https") and
                    u.username is None and u.port != 0)
    except ValueError:
        return False


def sanitize(raw, source, now, verified=True):
    kind = raw.get("event_type")
    url = raw.get("source_url")
    if kind not in ORDER or not valid_url(url):
        return None
    provider, model = (raw.get(k) for k in ("provider", "model_id"))
    if not all(isinstance(v, str) and re.fullmatch(r"[\w./:@+~-]{1,200}", v)
               and "MACHINE_READABLE" not in v for v in (provider, model)):
        return None
    details = {}
    fields = raw.get("details")
    if not isinstance(fields, dict):
        fields = {}
    for key, value in fields.items():
        if key == "effective_date":
            if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                continue
            try:
                details[key] = date.fromisoformat(value).isoformat()
            except ValueError:
                continue
        elif re.fullmatch(r"(old|new)_(input_price|output_price|context)", key):
            if value is None or type(value) is int or (type(value) is float and math.isfinite(value)):
                details[key] = value
    return DigestEvent(kind, "breaking" if kind in ORDER[:2] else "info", source,
                       provider, model, text(raw.get("title"), 140) or model,
                       text(raw.get("summary"), 280), details, url, now, verified)
