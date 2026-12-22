from dataclasses import asdict
from html import escape
import json
from .diff import order


def render(report, prefix):
    data = asdict(report)
    day = report.generated_at[:10]
    groups = {"breaking": [], "added": [], "changed": [], "errors": []}
    events = sorted(report.events, key=order)
    data["events"] = [asdict(e) for e in events]
    for e in events:
        group = "breaking" if e.severity == "breaking" else (
            "added" if e.event_type == "added" else "changed")
        label = "" if e.verified else "[未核实] "
        groups[group].append((f"{label}{e.provider}: {e.title} {e.summary}", e.source_url))
    for err in report.errors:
        groups["errors"].append((f"{err.source_name}: {err.stage} {err.message}", ""))
    counts = {k: len(v) for k,v in groups.items()}
    data.update(schema_version="1.0", date=day, summary=counts)
    subject = f"{prefix} {day} | " + "Breaking:{breaking} Added:{added} Changed:{changed}".format(**counts)
    if report.errors:
        subject += f" | Warn:{len(report.errors)}"
    if report.mode == "bootstrap":
        subject = f"{prefix} 初始化完成 | 已纳管 {len(report.baselines)} 个信源"
    lines = [f"{k}: {v} 条基线记录" for k,v in report.baselines.items()]
    html = [f"<p>{escape(line)}</p>" for line in lines]
    headings = ("Breaking (下架/弃用)", "Added (新增模型)", "Changed (价格/上下文变更)", "Warnings (异常信源)")
    for heading, rows in zip(headings, groups.values()):
        if rows:
            lines.append("## " + heading)
            html.append(f"<h2>{heading}</h2>")
        for line, url in rows:
            lines.append(f"- {line} {url}")
            link = f' <a href="{escape(url)}">来源</a>' if url else ""
            html.append(f"<p>{escape(line)}{link}</p>")
    payload = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    lines.extend(["--- MACHINE_READABLE_DIGEST_JSON_START ---", "```json", payload,
                  "```", "--- MACHINE_READABLE_DIGEST_JSON_END ---"])
    html.append(f"<pre><code>{escape(payload)}</code></pre>")
    return subject, "\n".join(lines), "\n".join(html)
