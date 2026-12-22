import httpx
import json
import pytest
from ai_model_digest.llm_cleaner import clean


@pytest.mark.parametrize("code", [429, 500, 200, None])
def test_fallback(monkeypatch, code):
    monkeypatch.setenv("LLM_API_KEY", "mock" if code else "")
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(code)))
    item = dict(title="<b>title</b>",body="RAW BODY",url="https://a")
    events, errors = clean(client,dict(id="s",name="s",provider="p"),[item],"")
    assert errors[0].stage == "llm_clean" and not events[0].verified
    assert events[0].title == "title" and "RAW BODY" not in str(events)


def test_batch_rejects_echo_and_injected_links(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "mock")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.org")
    calls = []
    def respond(request):
        calls.append(request)
        row = dict(event_type="deprecated", model_id="m", provider="p",
                   source_url="https://a", summary="RAW BODY", title="RAW BODY",
                   details={"prompt":"RAW BODY","effective_date":"2026-12-31"})
        content = json.dumps([row, dict(row,source_url="javascript:bad"),
                              dict(row,event_type="execute")])
        return httpx.Response(200,json={"choices":[{"message":{"content":content}}]})
    client = httpx.Client(transport=httpx.MockTransport(respond))
    items = [dict(title="t",body="RAW BODY",url="https://"+v) for v in "ab"]
    events, errors = clean(client,dict(id="s",name="s"),items,"")
    assert len(calls) == len(events) == 1 and not errors
    assert events[0].verified and events[0].severity == "breaking"
    assert "RAW BODY" not in str(events)


def test_fenced_mixed_batch(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "mock")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.org")
    row = dict(event_type="added", provider="p", source_url="https://a")
    rows = [dict(row, model_id="first"), None, [], "bad", row,
            dict(row, model_id="last", details=None)]

    def respond(request):
        assert json.loads(request.content)["temperature"] == 0
        content = "  ```json\n" + json.dumps(rows) + "\n```  "
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        events, errors = clean(client, dict(id="s", name="s"),
                               [dict(title="t", url="https://a")], "")
    assert not errors and [e.model_id for e in events] == ["first", "last"]
