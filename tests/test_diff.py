from dataclasses import replace
from ai_model_digest.diff import changed, diff
from ai_model_digest.models import ModelRecord


def test_changes():
    m = ModelRecord("m", "p", "name", "https://example.org")
    assert not diff({"m": m}, {"m": replace(m, name="other")}, "s", "")
    assert changed(1, 1.01) and changed(None, 0) and changed(0, 1e-8)
    assert not changed(1, 1.009) and not changed(.00001, .000011)
