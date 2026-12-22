from decimal import Decimal
from urllib.parse import quote
from ..models import ModelRecord


def price(value):
    if value is not None and Decimal(str(value)) >= 0:
        return float(Decimal(str(value)) * 1000000)


def parse(response, s):
    for row in response.json()["data"]:
        architecture = row.get("architecture") or {}
        if not set(s["output_modalities"]).intersection(architecture.get("output_modalities") or []):
            continue
        mid = row["id"]
        cost = row.get("pricing") or {}
        yield ModelRecord(mid, mid.split("/")[0], row["name"],
                          "https://openrouter.ai/" + quote(mid, safe="/:"),
                          row.get("status", "active"), row.get("context_length"),
                          price(cost.get("prompt")), price(cost.get("completion")))
