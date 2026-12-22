import httpx
from ai_model_digest.adapters.base import collect
from ai_model_digest.snapshots import Snapshots
from ai_model_digest.adapters import openrouter, models_dev, github_releases, rss_feed


def test_models():
    row = dict(id="p/m", name="m", architecture=dict(output_modalities=["text"]),
               pricing=dict(prompt="0.000002"), limit={}, cost=dict(input=2))
    a = next(openrouter.parse(httpx.Response(200,json=dict(data=[row])), dict(output_modalities=["text"])))
    b = next(models_dev.parse(httpx.Response(200,json={"p":{"models":{"m":row}}}), dict(providers=["p"])))
    assert a.input_price_per_million == b.input_price_per_million == 2


def test_feeds():
    xml = "<rss><channel><item><link>https://a</link></item></channel></rss>"
    assert next(rss_feed.parse(httpx.Response(200,text=xml),dict(max_items=1)))["id"] == "https://a"
    row = dict(id=1,tag_name="v1",html_url="https://a")
    assert next(github_releases.parse(httpx.Response(200,json=[row]),dict(max_items=1)))["id"] == "1"


def test_seen_ids(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "")
    store = Snapshots(tmp_path)
    source = dict(type="github_releases",repo="a/b",max_items=2,id="s",name="s",enabled=True)
    store.save({"s":{"seen_ids":[str(i) for i in range(200)]}})
    rows = [dict(id=i,tag_name=str(i),html_url="https://a") for i in (201,0)]
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200,json=rows)))
    report, pending = collect(client,[source],store,"")
    assert [e.title for e in report.events] == ["201"]
    assert len(pending["s"]["seen_ids"]) == 200
    store.save(pending)
    report, _ = collect(client,[source],store,"")
    assert not report.events and not report.errors


def test_missing_and_null_inventory_fields():
    rows = [{"id": "p/a", "name": "a"}, {"id": "p/b", "name": "b", "architecture": None},
            {"id": "p/c", "name": "c", "architecture": {"output_modalities": None}}]
    for mid, extra in [("p/d", {}), ("p/e", {"pricing": None})]:
        rows.append(dict(id=mid, name=mid, architecture={"output_modalities": ["text"]}, **extra))
    models = list(openrouter.parse(httpx.Response(200, json={"data": rows}),
                                   {"output_modalities": ["text"]}))
    assert [m.model_id for m in models] == ["p/d", "p/e"]
    assert all(m.input_price_per_million is None for m in models)
    data = {"p": {"models": {"a": {"name": "a"}, "b": {"name": "b", "limit": None, "cost": None}}}}
    models = list(models_dev.parse(httpx.Response(200, json=data), {"providers": ["missing", "p"]}))
    assert len(models) == 2
    assert all(m.context_length is None and m.output_price_per_million is None for m in models)


def test_feed_missing_empty_and_alternate_links():
    rss = """<rss><channel><item/><item><link/></item><item><link>  </link></item>
             <item><link>https://a</link></item></channel></rss>"""
    atom = """<feed xmlns="http://www.w3.org/2005/Atom">
              <entry><link rel="self" href="https://self"/><link rel="alternate" href="https://a"/></entry>
              <entry><link rel="self" href="https://self"/><link href="https://b"/></entry></feed>"""
    for xml, expected in [(rss, ["https://a"]), (atom, ["https://a", "https://b"])]:
        items = rss_feed.parse(httpx.Response(200, text=xml), {"max_items": 10})
        assert [i["url"] for i in items] == expected
