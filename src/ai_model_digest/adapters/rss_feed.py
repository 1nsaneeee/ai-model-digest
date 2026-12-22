from xml.etree import ElementTree as ET
from ..sanitizer import valid_url


def parse(response, s):
    root = ET.fromstring(response.content)
    if root.tag == "rss" and root.find("channel") is not None:
        rows = root.findall("channel/item")
    elif root.tag.endswith("feed"):
        rows = root.findall("{*}entry")
    else:
        raise ValueError("not a feed")
    for row in rows[:s["max_items"]]:
        links = sorted(row.findall("{*}link"),
                       key=lambda link: link.get("rel") not in (None, "alternate"))
        for link in links:
            url = (link.get("href") or link.text or "").strip()
            if valid_url(url):
                break
        else:
            continue
        yield dict(id=row.findtext("{*}guid") or row.findtext("{*}id") or url,
                   title=row.findtext("{*}title", ""), url=url,
                   body=row.findtext("{*}description") or row.findtext("{*}content")
                   or row.findtext("{*}summary", ""))
