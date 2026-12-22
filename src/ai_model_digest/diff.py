from decimal import Decimal
from .sanitizer import ORDER, sanitize


def changed(a, b):
    if a == b:
        return False
    if a in (None, 0) or b in (None, 0):
        return True
    a, b = Decimal(str(a)), Decimal(str(b))
    return abs(a-b) > Decimal("0.000001") and abs(a-b) * 100 >= abs(a)


def order(e):
    return ORDER.index(e.event_type), e.provider, e.model_id


def diff(old, new, source, now):
    events = []
    for key in old.keys() | new.keys():
        a, b = old.get(key), new.get(key)
        record = b or a
        changes = {}
        if not a or not b:
            changes["added" if b else "removed"] = {}
        else:
            if a.status != "deprecated" and b.status == "deprecated":
                changes["deprecated"] = {}
            for field in ("input_price", "output_price"):
                x, y = (getattr(r, field + "_per_million") for r in (a, b))
                if changed(x, y):
                    changes.setdefault("price_changed", {}).update(
                        {"old_"+field: x, "new_"+field: y})
            if a.context_length != b.context_length:
                changes["context_changed"] = dict(old_context=a.context_length,
                                                  new_context=b.context_length)
        for kind, details in changes.items():
            event = sanitize(dict(vars(record), event_type=kind, details=details,
                                  title=f"{kind}: {record.model_id}",
                                  summary=", ".join(f"{k}={v}" for k,v in details.items())),
                             source, now)
            if not event:
                raise ValueError("invalid model")
            events.append(event)
    return sorted(events, key=order)
