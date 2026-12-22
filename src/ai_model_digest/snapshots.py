import json
from pathlib import Path


class Snapshots:
    def __init__(self, root):
        self.root = Path(root)

    def read(self, key):
        path = self.root / f"{key}.json"
        return json.loads(path.read_text(encoding="utf8")) if path.exists() else None

    def save(self, pending):
        for key, data in pending.items():
            self.root.mkdir(parents=True, exist_ok=True)
            path = self.root / f"{key}.json"
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True,
                                      indent=2, allow_nan=False), encoding="utf8")
            tmp.replace(path)
