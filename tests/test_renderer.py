import json
from ai_model_digest.models import DigestReport
from ai_model_digest.renderer import render


def test_json():
    subject, plain, html = render(DigestReport("2026-01-01", [], [], {}), "[ModelDigest]")
    assert subject == "[ModelDigest] 2026-01-01 | Breaking:0 Added:0 Changed:0"
    assert json.loads(plain.split("```json")[1].split("```")[0])["schema_version"] == "1.0"
    assert "<pre><code>" in html
