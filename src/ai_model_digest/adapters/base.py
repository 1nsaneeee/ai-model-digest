import math
import os
from xml.etree.ElementTree import ParseError
import httpx
from ..diff import diff
from ..models import SourceError, ModelRecord, DigestReport
from ..llm_cleaner import clean
from . import openrouter, models_dev, github_releases, rss_feed
from ..sanitizer import valid_url

ADAPTERS = dict(openrouter_models=openrouter, models_dev=models_dev,
                github_releases=github_releases, rss_feed=rss_feed)


def fetch(client, s):
    headers = {}
    if s["type"] == "github_releases":
        url = f"https://api.github.com/repos/{s['repo']}/releases?per_page={s['max_items']}"
        if token := os.getenv("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + token
    else:
        url = s["url"]
    return client.get(url, headers=headers).raise_for_status()


def parse(response, s):
    rows = ADAPTERS[s["type"]].parse(response, s)
    result = {}
    if s["type"] in ("rss_feed", "github_releases"):
        for item in rows:
            if not valid_url(item["url"]) or not item["id"]:
                raise ValueError("feed item")
            result[item["id"]] = item
    else:
        for m in rows:
            for value in (m.input_price_per_million, m.output_price_per_million):
                if value is not None and not math.isfinite(value):
                    raise ValueError("price")
            if m.context_length is not None and type(m.context_length) != int:
                raise ValueError("context")
            result[f"{m.provider}/{m.model_id}"] = m
        if not result:
            raise ValueError("empty inventory")
    return result


def collect(client, sources, store, now):
    report = DigestReport(now, [], [], {})
    pending = {}
    for s in sources:
        if not s["enabled"]:
            continue
        key = s["id"]
        old = store.read(key)
        stage = "fetch"
        try:
            response = fetch(client, s)
            stage = "parse"
            rows = parse(response, s)
            if s["type"] in ("rss_feed", "github_releases"):
                seen = old["seen_ids"] if old is not None else []
                fresh = [item for i,item in rows.items() if i not in seen]
                if fresh and old is not None:
                    events, errors = clean(client, s, fresh, now)
                    report.events.extend(events)
                    report.errors.extend(errors)
                pending[key] = {"seen_ids": list(dict.fromkeys([*rows, *seen]))[:200]}
            else:
                if old is not None:
                    previous = {k: ModelRecord(**v) for k,v in old["models"].items()}
                    report.events.extend(diff(previous, rows, key, now))
                pending[key] = {"models": {k: vars(v) for k,v in rows.items()}}
            if old is None:
                report.baselines[key] = len(pending[key].get("seen_ids", rows))
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError,
                ParseError, ArithmeticError, IndexError) as exc:
            reason = type(exc).__name__
            if isinstance(exc, httpx.HTTPStatusError):
                reason = f"HTTP {exc.response.status_code}"
            report.errors.append(SourceError(key, s["name"], stage, reason))
    if pending and len(pending) == len(report.baselines):
        report.mode = "bootstrap"
    return report, pending
