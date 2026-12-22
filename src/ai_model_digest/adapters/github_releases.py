def parse(response, s):
    for row in response.json()[:s["max_items"]]:
        yield dict(id=str(row["id"]), title=row.get("name") or row["tag_name"],
                   url=row["html_url"], body=row.get("body") or "")
