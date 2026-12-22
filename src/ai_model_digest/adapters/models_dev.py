from ..models import ModelRecord


def parse(response, s):
    data = response.json()
    for provider in s["providers"]:
        models = (data.get(provider) or {}).get("models") or {}
        for mid, row in models.items():
            cost = row.get("cost") or {}
            limit = row.get("limit") or {}
            yield ModelRecord(mid, provider, row["name"], "https://models.dev/#"+provider,
                              row.get("status", "active"), limit.get("context"),
                              cost.get("input"), cost.get("output"))
