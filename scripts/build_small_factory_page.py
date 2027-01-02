"""Write pages/factory-small.html: the Small factory view.

The page is a thin client over pages/data/small-factory.json (our own Small runs: runs, current,
next). It re-reads that file on every load and every 5 minutes, so it follows each run without a
rebuild. The state-size block is static (from docs/SMALL_MODEL_INTEGRATION.md).
Run: python scripts/build_small_factory_page.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pages" / "factory-small.html"

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="nav" content="hide">
<title>Small factory</title>
<style>
  :root { color-scheme: dark; }
  body { margin: 0; background: #14171c; color: #e6e9ee; font: 15px/1.5 -apple-system, "Segoe UI", Roboto, sans-serif; }
  main { max-width: 980px; margin: 0 auto; padding: 28px 20px 60px; }
  h1 { font-size: 26px; margin: 0 0 6px; }
  h2 { font-size: 17px; margin: 30px 0 8px; color: #9fb3c8; }
  p { margin: 6px 0; }
  .hint, .foot { color: #8b95a5; font-size: 13px; }
  table { border-collapse: collapse; width: 100%; margin: 6px 0 2px; }
  th, td { text-align: left; padding: 6px 10px; border-bottom: 1px solid #262b34; vertical-align: top; }
  th { color: #9fb3c8; font-weight: 600; font-size: 13px; }
  td.num, th.num { text-align: right; white-space: nowrap; }
  td.nowrap { white-space: nowrap; }
  td.what { max-width: 420px; }
</style>
</head>
<body>
<main>
<h1>Small factory</h1>
<p class="hint" id="status">Loading...</p>

<h2>Small state size</h2>
<table>
 <thead><tr><th>Model</th><th class="num">Card</th><th class="num">Note</th><th class="num">Per card + note</th></tr></thead>
 <tbody>
  <tr><td>Small, shipped quantized state</td><td class="num">1,521 B</td><td class="num">1,315 B</td><td class="num">2,836 B</td></tr>
  <tr><td>Small, unquantized (float32)</td><td class="num">8,960 B</td><td class="num">4,608 B</td><td class="num">13,568 B</td></tr>
  <tr><td>Big, unquantized (float32)</td><td class="num">52,224 B</td><td class="num">34,816 B</td><td class="num">87,040 B</td></tr>
 </tbody>
</table>
<p class="hint">Small's quantized state is 97.1% smaller than unquantized Big's card state and 96.2% smaller than its note state (96.7% per card + note).</p>

<h2>Current run</h2>
<div id="current"></div>
<h2>Next run</h2>
<div id="next"></div>

<h2>Dataset</h2>
<p>Private dataset (anki-revlogs-private Hugging Face snapshot, 2027-01-01). The review duration is used as an input feature (masked to 0 for the review being predicted), and intervals are end-to-start (review duration subtracted). Each card's review history is capped at its first 256 reviews.</p>
<table>
 <thead><tr><th>Split</th><th class="num">Donors</th><th>Use</th></tr></thead>
 <tbody>
  <tr><td>train</td><td class="num">8,499</td><td>training, 764,577,897 reviews per epoch</td></tr>
  <tr><td>validation (stopping)</td><td class="num">302</td><td>scored after every epoch</td></tr>
  <tr><td>test</td><td class="num">704</td><td>scored after the last epoch</td></tr>
 </tbody>
</table>
<p class="hint">9,505 donors and 798,603,149 reviews in total after the 256-review cap (0.19% of reviews cut). The snapshot also contains 748 left-out and 1,266 new donors, which these runs do not use.</p>

<p class="foot" id="foot"></p>
</main>
<script>
const SRC = 'data/small-factory.json';
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function fmtUpdated(s) {
  const d = new Date(s);
  if (!s || isNaN(d)) return 'unknown';
  const p = (n) => String(n).padStart(2, '0');
  return p(d.getUTCDate()) + '-' + p(d.getUTCMonth() + 1) + '-' + d.getUTCFullYear() + ', ' + p(d.getUTCHours()) + ':' + p(d.getUTCMinutes()) + ' UTC';
}

async function load() {
  const r = await fetch(SRC + '?t=' + Date.now(), { cache: 'no-store' });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return await r.json();
}

function render(data) {
  document.getElementById('current').innerHTML = data.current
    ? '<p><b>' + esc(data.current.id) + '</b> ' + esc(data.current.what || '') +
      (data.current.started ? ' - started ' + esc(data.current.started) : '') + '</p>'
    : '<p>None</p>';
  document.getElementById('next').innerHTML = data.next
    ? '<p><b>' + esc(data.next.id) + '</b> ' + esc(data.next.what || '') + '</p>'
    : '<p>None</p>';
  document.getElementById('status').textContent = 'Updated on ' + fmtUpdated(data.updated);
  document.getElementById('foot').textContent = 'Our own two-head (Instant + Curve) Small runs only.';
}

load().then((d) => {
  render(d);
  setInterval(() => load().then(render).catch(() => {}), 300000);
}).catch((err) => {
  document.getElementById('status').textContent = 'Could not load data: ' + err.message;
});
</script>
</body>
</html>
"""

OUT.write_text(HTML, encoding="utf-8", newline="\n")
print("wrote", OUT, len(HTML), "bytes")
