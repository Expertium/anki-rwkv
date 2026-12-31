"""Build a small, Small-model-only factory page from pages/data/factory-curated.json.

usage: python scripts/build_small_factory_page.py
Writes pages/factory-small.html (a single static file, no build step).
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "pages" / "data" / "factory-curated.json"
OUT = ROOT / "pages" / "factory-small.html"


def esc(text):
    return html.escape(str(text or ""), quote=True)


def plain(text):
    text = re.sub(r"<(?:strong|em|b|i)>", "", str(text or ""))
    return re.sub(r"<[^>]+>", "", text)


def is_small(item):
    if item.get("track") == "small model" or item.get("size") == "Small":
        return True
    name = str(item.get("name") or item.get("what") or "")
    if not re.search(r"\bSmall\b", name):
        return False
    return not (re.search(r"\bBig\b", name) or re.search(r"\bTiny\b", name))


CSS = """
:root{--bg:#0f1216;--panel:#171c22;--line:#2a323c;--fg:#e6edf3;--muted:#93a1b1;--accent:#5aa9ff}
*{box-sizing:border-box}
body{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
.wrap{max-width:1120px;margin:0 auto;padding:18px 20px 60px}
h1{font-size:24px;margin:6px 0 2px}h2{font-size:17px;margin:28px 0 8px;color:#c8d4e0}
.sub{color:var(--muted);font-size:13px;margin:0 0 6px}
a{color:var(--accent)}
.row{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:8px 0}
.row .meta{color:var(--muted);font-size:12px;margin-bottom:2px}
.row .name{font-weight:600}
.row .take{color:#d5dde6;font-size:14px;margin-top:3px}
table{border-collapse:collapse;width:100%;margin-top:6px}
th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--line);font-size:13px;vertical-align:top}
th{color:var(--muted);font-weight:500}
.num{text-align:right;font-variant-numeric:tabular-nums}
.tag{display:inline-block;font-size:11px;color:var(--muted);border:1px solid var(--line);border-radius:6px;padding:0 6px;margin-right:6px}
"""


def block(title, items, empty="Nothing here yet."):
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    out = [f'<h2 id="{slug}">{esc(title)}</h2>']
    if not items:
        out.append(f'<p class="sub">{esc(empty)}</p>')
    out.extend(items)
    return "\n".join(out)


def main():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    ranking = (data.get("leaders") or {}).get("ranking") or []
    small_rank = [r for r in ranking if r.get("size") == "Small"]
    results = [r for r in data.get("results", []) if is_small(r)]
    plan = [p for p in data.get("plan", []) if is_small(p)]
    backlog = [b for b in data.get("backlog", []) if is_small(b)]

    parts = []
    parts.append('<h1>Small model factory</h1>')
    parts.append('<p class="sub">Only the Small model (no Big or Tiny). A small static extract of '
                 '<a href="factory.html">the full factory page</a>, rebuilt from pages/data/factory-curated.json '
                 'by scripts/build_small_factory_page.py.</p>')

    if small_rank:
        rows = []
        for r in small_rank[-12:][::-1]:
            rows.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td>'
                        '<td class="num">%s</td><td class="num">%s</td></tr>' % (
                            esc(r.get("id")), esc(r.get("date")), esc(r.get("name")),
                            esc(r.get("variant", "")),
                            esc("%.5f" % r["curve"]) if isinstance(r.get("curve"), (int, float)) else "",
                            esc("%.5f" % r["instant"]) if isinstance(r.get("instant"), (int, float)) else ""))
        table = ('<table><tr><th>id</th><th>date</th><th>name</th><th>variant</th>'
                 '<th class="num">curve</th><th class="num">instant</th></tr>' + "".join(rows) + '</table>')
        parts.append(block("Small leaders", [table], "No Small rows in the leaders table."))

    now = []
    for p in plan[:25]:
        now.append('<div class="row"><div class="meta"><span class="tag">%s</span>%s</div>'
                   '<div class="name">%s</div><div class="take">%s</div></div>' % (
                       esc(p.get("id")), esc(p.get("when", "")), esc(plain(p.get("what"))),
                       esc(plain(p.get("decides", "")))))
    parts.append(block("Plan (Small)", now, "No Small plan items."))

    res = []
    for r in results[:80]:
        takeaway = plain(r.get("takeaway") or (r.get("detail") or {}).get("takeaway") or "")
        detail = r.get("detail") if isinstance(r.get("detail"), dict) else {}
        res.append('<div class="row"><div class="meta"><span class="tag">%s</span>%s &middot; %s</div>'
                   '<div class="name">%s</div><div class="take">%s</div></div>' % (
                       esc(r.get("id")), esc(r.get("date", "")), esc(r.get("track", "")),
                       esc(plain(r.get("name"))), esc(takeaway or plain(detail.get("verdict", "")))))
    parts.append(block("Recent results (Small)", res, "No Small results."))

    bl = []
    for b in backlog[:30]:
        text = b.get("what") or b.get("text") or b.get("title") or json.dumps(b)[:200]
        bl.append('<div class="row"><div class="meta"><span class="tag">%s</span></div>'
                  '<div class="take">%s</div></div>' % (esc(b.get("id", "")), esc(plain(text))))
    parts.append(block("Backlog (Small)", bl, "No Small backlog items."))

    page = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<meta name=\"nav-label\" content=\"Small factory\">\n"
            "<meta name=\"nav-order\" content=\"40\">\n"
            "<title>Small model factory</title>\n<style>" + CSS + "</style>\n</head>\n<body>\n"
            "<div class=\"wrap\">\n" + "\n".join(parts) + "\n</div>\n</body>\n</html>\n")
    OUT.write_text(page, encoding="utf-8", newline="\n")
    print("wrote", OUT, len(page), "bytes;", len(small_rank), "leader rows,", len(results), "results,", len(plan), "plan,", len(backlog), "backlog")


if __name__ == "__main__":
    main()
