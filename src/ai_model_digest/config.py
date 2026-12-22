import re
from pathlib import Path
from urllib.parse import urlsplit
import yaml


def load(path):
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf8"))
    if cfg["timezone"] != "Asia/Shanghai" or type(cfg["send_when_empty"]) != bool:
        raise ValueError("timezone/send_when_empty")
    if not isinstance(cfg["sources"], list) or not isinstance(cfg["subject_prefix"], str) or not cfg["subject_prefix"].strip():
        raise ValueError("sources/subject_prefix")
    ids = set()
    for s in cfg["sources"]:
        kind = s["type"]
        if kind not in ("openrouter_models", "models_dev", "github_releases", "rss_feed"):
            raise ValueError("type")
        if not re.fullmatch(r"[\w-]+", s["id"]) or s["id"].lower() in ids:
            raise ValueError("id")
        ids.add(s["id"].lower())
        if type(s["enabled"]) != bool or not s["name"].strip():
            raise ValueError("enabled/name")
        if kind == "github_releases":
            if not re.fullmatch(r"[\w.-]+/[\w.-]+", s["repo"]):
                raise ValueError("repo")
        else:
            url = urlsplit(s["url"])
            if url.scheme not in ("https", "http") or not url.hostname:
                raise ValueError("url")
        if kind in ("github_releases", "rss_feed"):
            if type(s["max_items"]) != int or s["max_items"] < 1:
                raise ValueError("max_items")
            if kind == "rss_feed" and not s["provider"].strip():
                raise ValueError("provider")
        else:
            values = s["providers" if kind == "models_dev" else "output_modalities"]
            if not isinstance(values, list) or not values or not all(v.strip() for v in values):
                raise ValueError("filter")
    return cfg
