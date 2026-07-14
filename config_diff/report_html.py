"""Xuất báo cáo HTML side-by-side, tự chứa (inline CSS/JS), không cần thư viện ngoài."""

import html

from . import differ

_TEMPLATE = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<title>So sánh config: {title}</title>
<style>
  :root {{ --add:#2e7d32; --rem:#c62828; --chg:#e65100; }}
  * {{ box-sizing:border-box; }}
  body {{ font-family:Consolas,Menlo,monospace; margin:0; background:#f5f6f8; color:#1a1a1a; }}
  header {{ background:#1f3a5f; color:#fff; padding:14px 20px; }}
  header h1 {{ font-size:16px; margin:0 0 6px; }}
  header .files {{ font-size:12px; opacity:.9; }}
  .bar {{ position:sticky; top:0; background:#fff; border-bottom:1px solid #ddd;
          padding:10px 20px; display:flex; gap:14px; align-items:center; flex-wrap:wrap; z-index:5; }}
  .bar input {{ padding:6px 10px; width:320px; font-size:13px; }}
  .pill {{ padding:3px 10px; border-radius:12px; font-size:12px; cursor:pointer; user-select:none;
           border:1px solid transparent; }}
  .pill.ADDED {{ background:#e8f5e9; color:var(--add); border-color:#a5d6a7; }}
  .pill.REMOVED {{ background:#ffebee; color:var(--rem); border-color:#ef9a9a; }}
  .pill.CHANGED {{ background:#fff3e0; color:var(--chg); border-color:#ffcc80; }}
  .pill.off {{ opacity:.35; text-decoration:line-through; }}
  table {{ border-collapse:collapse; width:100%; font-size:12.5px; }}
  th,td {{ border:1px solid #e2e2e2; padding:6px 8px; text-align:left; vertical-align:top;
           word-break:break-word; }}
  th {{ background:#eef1f5; position:sticky; top:56px; }}
  td.kind {{ font-weight:bold; white-space:nowrap; }}
  tr.ADDED td.kind {{ color:var(--add); }}
  tr.REMOVED td.kind {{ color:var(--rem); }}
  tr.CHANGED td.kind {{ color:var(--chg); }}
  tr.ADDED td.vB {{ background:#e8f5e9; }}
  tr.REMOVED td.vA {{ background:#ffebee; }}
  tr.CHANGED td.vA {{ background:#fff3e0; }}
  tr.CHANGED td.vB {{ background:#fff8e1; }}
  .path {{ color:#555; }}
  .count {{ font-size:12px; color:#555; margin-left:auto; }}
  .mod {{ background:#dfe6ef; font-weight:bold; }}
</style></head><body>
<header>
  <h1>Báo cáo so sánh config — {ntitle} khác biệt</h1>
  <div class="files">A: {file_a}<br>B: {file_b}</div>
</header>
<div class="bar">
  <input id="q" placeholder="Lọc theo path / giá trị…" oninput="apply()">
  <span class="pill ADDED" data-k="ADDED" onclick="toggle(this)">ADDED {n_add}</span>
  <span class="pill REMOVED" data-k="REMOVED" onclick="toggle(this)">REMOVED {n_rem}</span>
  <span class="pill CHANGED" data-k="CHANGED" onclick="toggle(this)">CHANGED {n_chg}</span>
  <span class="count" id="count"></span>
</div>
<table id="t">
<thead><tr><th>Kind</th><th>Module</th><th>Path</th><th>Giá trị (A)</th><th>Giá trị (B)</th></tr></thead>
<tbody>
{rows}
</tbody></table>
<script>
const off = new Set();
function toggle(el){{ const k=el.dataset.k; el.classList.toggle('off');
  if(off.has(k)) off.delete(k); else off.add(k); apply(); }}
function apply(){{
  const q=document.getElementById('q').value.toLowerCase();
  let shown=0;
  document.querySelectorAll('#t tbody tr').forEach(tr=>{{
    const k=tr.className.trim();
    const hitText = tr.innerText.toLowerCase().includes(q);
    const vis = hitText && !off.has(k);
    tr.style.display = vis ? '' : 'none';
    if(vis) shown++;
  }});
  document.getElementById('count').textContent = 'Hiển thị '+shown+' dòng';
}}
apply();
</script>
</body></html>"""


def _esc(v):
    return html.escape(differ._fmt(v))


def write_html(changes, out_path, file_a, file_b):
    counts = {"ADDED": 0, "REMOVED": 0, "CHANGED": 0}
    rows = []
    for c in sorted(changes, key=lambda x: (x.module, x.kind, x.path)):
        counts[c.kind] += 1
        rows.append(
            f'<tr class="{c.kind}">'
            f'<td class="kind">{c.kind}</td>'
            f'<td>{html.escape(c.module)}</td>'
            f'<td class="path">{html.escape(c.path)}</td>'
            f'<td class="vA">{_esc(c.old)}</td>'
            f'<td class="vB">{_esc(c.new)}</td></tr>'
        )
    page = _TEMPLATE.format(
        title=html.escape(f"{_base(file_a)} vs {_base(file_b)}"),
        ntitle=len(changes),
        file_a=html.escape(file_a),
        file_b=html.escape(file_b),
        n_add=counts["ADDED"],
        n_rem=counts["REMOVED"],
        n_chg=counts["CHANGED"],
        rows="\n".join(rows),
    )
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    return out_path


def _base(path):
    import os
    return os.path.basename(path)
