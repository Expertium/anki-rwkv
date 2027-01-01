"""Write pages/factory-small.html: the Small-only view of the live factory data.

The page is a thin client: on every load it fetches the live upstream factory data
(https://jschoreels.github.io/anki-rwkv/data/factory.json, which GitHub Pages serves with
Access-Control-Allow-Origin: *), falling back to the copy in this build. It therefore follows
each factory run without a rebuild, and shows only Small two-head models.

usage: python scripts/build_small_factory_page.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pages" / "factory-small.html"

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="nav" content="hide">
<title>Small factory</title>
<style>
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: #0e1116; color: #d8dee9; font: 15px/1.45 system-ui, -apple-system, Segoe UI, sans-serif; }
main { max-width: 1100px; margin: 0 auto; padding: 28px 18px 60px; }
h1 { font-size: 28px; margin: 0 0 6px; letter-spacing: -.01em; }
h2 { font-size: 17px; margin: 34px 0 8px; color: #9fb3c8; text-transform: uppercase; letter-spacing: .06em; }
table { width: 100%; border-collapse: collapse; margin: 8px 0 4px; font-size: 14px; }
th, td { text-align: left; padding: 6px 10px; border-bottom: 1px solid #1e2632; vertical-align: top; }
th { color: #7d8ea3; font-weight: 600; }
td.num, th.num { text-align: right; white-space: nowrap; }
td.nowrap { white-space: nowrap; }
td.what { color: #c6d0dc; }
.hint, .sub, .foot { color: #7d8ea3; font-size: 13px; }
.foot { margin-top: 40px; }
.box { border: 1px solid #1e2632; border-radius: 6px; padding: 10px 14px; }
.box p { margin: 4px 0; }
</style>
</head>
<body>
<main>
<h1>Small factory</h1>
<p class="sub" id="status">Loading factory data&hellip;</p>

<h2>Small state size</h2>
<table>
<thead><tr><th>Model</th><th class="num">Card state</th><th class="num">Note state</th><th class="num">Per card + note</th></tr></thead>
<tbody>
<tr><td>Small, quantized (shipped compact state, 16+ answers)</td><td class="num">1,521 B</td><td class="num">1,315 B</td><td class="num">2,836 B</td></tr>
<tr><td>Small, unquantized (float32)</td><td class="num">8,960 B</td><td class="num">4,608 B</td><td class="num">13,568 B</td></tr>
<tr><td>Big, unquantized (float32)</td><td class="num">52,224 B</td><td class="num">34,816 B</td><td class="num">87,040 B</td></tr>
</tbody>
</table>
<p class="hint">Small's quantized state is 97.1% smaller than unquantized Big's card state, 96.2% smaller than its note state, and 96.7% smaller per card + note.</p>

<h2>Last 5 runs</h2>
<table id="runs">
<thead><tr><th>Date</th><th class="num">Curve LogLoss</th><th class="num">Instant LogLoss</th><th class="num">Card state</th><th class="num">Note state</th><th>What changed</th></tr></thead>
<tbody></tbody>
</table>

<h2>Current run</h2>
<div class="box" id="current"></div>
<h2>Next run</h2>
<div class="box" id="next"></div>
<p class="foot" id="foot"></p>
</main>
<script>
const UPSTREAM = 'https://jschoreels.github.io/anki-rwkv/data/factory.json';
const LOCAL = 'data/factory.json';
// The source notes carry HTML entities (&rsquo; etc.); decode them before escaping.
const decode = (s) => String(s ?? '').replace(/&(rsquo|lsquo|ldquo|rdquo|ndash|mdash|minus|nbsp|hellip);/g,
  (m, n) => ({ rsquo: '\u2019', lsquo: '\u2018', ldquo: '\u201c', rdquo: '\u201d', ndash: '\u2013',
    mdash: '\u2014', minus: '\u2212', nbsp: ' ', hellip: '\u2026' }[n] ?? m)).replace(/&amp;/g, '&');
const esc = (s) => String(decode(s)).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const smallRow = (row) => /small/i.test(String(row.track || row.size || ''));
const instantOnly = (row) => /instant[-\\s]?only/i.test([row.name, row.takeaway, row.detail && row.detail.verdict].join(' '));
const dateOf = (row) => (row.ended_at ? String(row.ended_at).slice(0, 10) : row.date ? '2026-' + row.date : '');
// Small's shipped compact state from 2026-11-19 on; the fork default before it.
const stateSize = (date) => (date >= '2026-11-19' ? [1521, 1315] : [1963, 1567]);
const bytes = (n) => n.toLocaleString('en-US') + ' B';

async function loadData() {
  for (const url of [UPSTREAM, LOCAL]) {
    try {
      const res = await fetch(url, { cache: 'no-store' });
      if (res.ok) return { data: await res.json(), source: url };
    } catch (err) {}
  }
  return null;
}

function renderRuns(data) {
  const past = (data.results || [])
    .filter((r) => smallRow(r) && !instantOnly(r) && typeof r.curve === 'number' && typeof r.instant === 'number')
    .sort((a, b) => dateOf(b).localeCompare(dateOf(a)))
    .slice(0, 5);
  const body = document.querySelector('#runs tbody');
  body.innerHTML = past.map((r) => {
    const [card, note] = stateSize(dateOf(r));
    return '<tr>' +
      '<td class="nowrap">' + esc(dateOf(r)) + '</td>' +
      '<td class="num">' + r.curve.toFixed(5) + '</td>' +
      '<td class="num">' + r.instant.toFixed(5) + '</td>' +
      '<td class="num">' + bytes(card) + '</td>' +
      '<td class="num">' + bytes(note) + '</td>' +
      '<td class="what">' + esc(r.name || r.takeaway || '') + '</td>' +
      '</tr>';
  }).join('') || '<tr><td colspan="6" class="hint">No Small two-head run with recorded log losses.</td></tr>';
}

function renderNow(data) {
  const now = data.now || [];
  const small = now.filter(smallRow);
  const other = now.filter((r) => !smallRow(r));
  let html = small.length
    ? small.map((r) => '<p><b>' + esc(r.id) + '</b> &middot; ' + esc(r.what || '') + '</p>').join('')
    : '<p>None</p>';
  if (other.length) {
    html += '<p class="hint">GPU busy with a non-Small run: ' + other.map((r) => esc((r.id || '') + ' ' + (r.what || ''))).join('; ') + '</p>';
  }
  document.getElementById('current').innerHTML = html;

  const queued = [...(data.waiting || []), ...((data.graph && data.graph.ready) || [])].filter(smallRow);
  document.getElementById('next').innerHTML = queued.length
    ? queued.map((r) => '<p><b>' + esc(r.id || r.ticket || '') + '</b> &middot; ' + esc(r.what || r.description || '') + '</p>').join('')
    : '<p>None</p>';
}

async function main() {
  const loaded = await loadData();
  if (!loaded) {
    document.getElementById('status').textContent = 'Could not load the factory data.';
    return;
  }
  const { data, source } = loaded;
  document.getElementById('status').textContent = 'Live factory data' + (data.generated_at ? ' (as of ' + data.generated_at + ')' : '');
  renderRuns(data);
  renderNow(data);
  document.getElementById('foot').textContent = 'Source: ' + source + ' . Small two-head models only.';
}

main();
setInterval(main, 300000);
</script>
</body>
</html>
"""

def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(TEMPLATE, encoding="utf-8", newline="\n")
    print("wrote", OUT, len(TEMPLATE.encode("utf-8")), "bytes")


if __name__ == "__main__":
    main()
