import json
from pathlib import Path
from unittest.mock import MagicMock
import httpx
import pytest
import yaml
from ai_model_digest import cli
from ai_model_digest.config import load
from ai_model_digest.mailer import send as smtp_send
from ai_model_digest.snapshots import Snapshots


@pytest.fixture
def app(tmp_path, monkeypatch):
    cfg = load(Path(__file__).resolve().parents[1] / "config/sources.yaml")
    cfg["sources"] = cfg["sources"][:2]
    cfg["sources"][1]["providers"] = ["p"]
    messages = []
    data = {"a": {}, "b": {}}
    def get(self, url, **kwargs):
        request = httpx.Request("GET", url)
        if "models.dev" in url:
            return httpx.Response(200, request=request, json={"p":{"models":{
                k:{"name":k,"limit":{},**v} for k,v in data.items()}}})
        return httpx.Response(get.status, request=request, json={"data":[dict(
            id="p/m",name="m",architecture=dict(output_modalities=["text"]),pricing={})]})
    get.status = 200
    monkeypatch.setattr(httpx.Client, "get", get)
    monkeypatch.setattr(cli.mailer, "send", lambda *parts: messages.append(parts))
    def run(*args):
        path = tmp_path / "cfg"
        path.write_text(yaml.safe_dump(cfg))
        return cli.main(["--config",str(path),"--snapshots-dir",str(tmp_path),*args])
    assert run() == 0
    return run, cfg, data, messages, get


def payload(messages):
    return json.loads(messages[-1][1].split("```json")[1].split("```")[0])


def test_cold_start(app):
    messages = app[3]
    assert len(messages) == 1 and "已纳管 2" in messages[0][0]
    assert payload(messages)["mode"] == "bootstrap" and not payload(messages)["events"]


def test_changes(app):
    run, _, data, messages, _ = app
    del data["a"]
    data.update(b=dict(status="deprecated",cost=dict(input=1)), c={})
    data["b"]["limit"] = {"context": 200}
    run()
    assert [e["event_type"] for e in payload(messages)["events"]] == [
        "removed","deprecated","added","price_changed","context_changed"]
    assert 'href="https://' in messages[-1][2]


def test_toggle_source(app):
    run, cfg, data, messages, _ = app
    cfg["sources"][1]["enabled"] = False
    data["c"] = {}
    run()
    assert len(messages) == 1
    cfg["sources"][1]["enabled"] = True
    run()
    assert len(messages) == 2


def test_silent(app):
    run, _, _, messages, _ = app
    assert run() == 0 and len(messages) == 1
    run("--force-send")
    assert len(messages) == 2


def test_partial_failure(app, tmp_path):
    run, _, data, messages, get = app
    path = tmp_path / "openrouter.json"
    before = path.stat().st_mtime_ns
    get.status = 503
    data["c"] = {}
    run()
    assert path.stat().st_mtime_ns == before
    assert payload(messages)["errors"][0]["stage"] == "fetch"
    assert payload(messages)["events"][0]["model_id"] == "c"
    run()
    assert not payload(messages)["events"]


def test_smtp_failure(app, tmp_path, monkeypatch):
    run, _, data, messages, _ = app
    def fail(*args):
        raise OSError()
    def files():
        return {p:p.read_bytes() for p in tmp_path.glob("*.json")}
    before = files()
    monkeypatch.setattr(cli.mailer, "send", fail)
    data["c"] = {}
    assert run("--dry-run") == 0 and files() == before
    assert run() != 0 and files() == before


def test_silent_feed_baseline_and_dedup(app, tmp_path, monkeypatch):
    run, cfg, _, messages, _ = app
    cfg["sources"].append(dict(id="feed", name="Feed", type="rss_feed", enabled=True,
                               provider="p", url="https://feed.test", max_items=10))
    get = httpx.Client.get
    calls = []
    item = "old"

    def feed_get(client, url, **kwargs):
        if url != "https://feed.test":
            return get(client, url, **kwargs)
        xml = f"<rss><channel><item><link>https://feed.test/{item}</link></item></channel></rss>"
        return httpx.Response(200, text=xml, request=httpx.Request("GET", url))

    def post(client, url, **kwargs):
        calls.append(url)
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"choices": [{"message": {"content": "[]"}}]})

    monkeypatch.setattr(httpx.Client, "get", feed_get)
    monkeypatch.setattr(httpx.Client, "post", post)
    monkeypatch.setenv("LLM_API_KEY", "mock")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.test")
    store = Snapshots(tmp_path)
    assert run("--dry-run") == 0 and store.read("feed") is None
    assert run() == 0 and store.read("feed")["seen_ids"] == ["https://feed.test/old"]
    assert not calls
    item = "unrelated"
    assert run() == 0 and run() == 0
    assert store.read("feed")["seen_ids"][0] == "https://feed.test/unrelated"
    assert len(calls) == 1 and len(messages) == 1


@pytest.mark.parametrize("missing", ["GMAIL_ADDRESS", "RECIPIENT_EMAIL", "GMAIL_APP_PASSWORD"])
def test_smtp_missing_variable(app, tmp_path, monkeypatch, capsys, missing):
    run, _, data, _, _ = app
    monkeypatch.setattr(cli.mailer, "send", smtp_send)
    monkeypatch.setenv("GMAIL_ADDRESS", "private@example.org")
    monkeypatch.setenv("RECIPIENT_EMAIL", "recipient@example.org")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "private-password")
    monkeypatch.delenv(missing)
    smtp = MagicMock()
    monkeypatch.setattr("smtplib.SMTP_SSL", smtp)
    data["new"] = {}
    before = Snapshots(tmp_path).read("models_dev")
    assert run() == 1
    assert capsys.readouterr().err.strip() == f"SMTP missing environment variable: {missing}"
    smtp.assert_not_called()
    assert Snapshots(tmp_path).read("models_dev") == before
