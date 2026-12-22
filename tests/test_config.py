from pathlib import Path
import pytest
import yaml
from ai_model_digest.config import load


def test_toggle_source(tmp_path):
    cfg = load(Path(__file__).resolve().parents[1] / "config/sources.yaml")
    source = cfg["sources"][-1]
    assert not source["enabled"]
    source["enabled"] = True
    path = tmp_path / "config"
    path.write_text(yaml.safe_dump(cfg))
    assert load(path)["sources"][-1]["enabled"]
    source["type"] = "unknown"
    path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError):
        load(path)
