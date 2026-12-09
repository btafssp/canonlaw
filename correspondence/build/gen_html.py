#!/usr/bin/env python3
"""Generate a standalone HTML lookup for the Berljak canon concordance."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "concordances.db"
OUT_PATH = HERE / "Index - Canon concordance.html"

QUERY_RE = re.compile(
    r"^(?:cc\.|canons?|cann?\.|c\.)?\s*(\d+)\s*(?:§+\s*(\d+(?:\s*-\s*\d+)?))?\s*$",
    re.I,
)


def load_data(db_path: Path) -> dict:
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cceo = cur.execute(
        "SELECT cic1983, cceo, cic1983_num, cic1983_num_to, cceo_num, cceo_num_to "
        "FROM cic1983_cceo"
    ).fetchall()
    cic1917 = cur.execute(
        "SELECT cic1983, cic1917, cic1983_num, cic1983_num_to, cic1917_num, cic1917_num_to "
        "FROM cic1983_cic1917"
    ).fetchall()
    idx_rows = cur.execute(
        "SELECT table_name, row_id, code, canon FROM canon_index"
    ).fetchall()
    conn.close()

    def pack(rows):
        return [[a, b, an, at, bn, bt] for a, b, an, at, bn, bt in rows]

    # Map 1-based SQLite id to 0-based array index: ids are insertion order
    # starting at 1 and were never deleted, so index = id - 1.
    idx: dict[str, dict[str, dict[str, list[int]]]] = {
        "1983": defaultdict(lambda: {"c": [], "s": []}),
        "1990": defaultdict(lambda: {"c": [], "s": []}),
        "1917": defaultdict(lambda: {"c": [], "s": []}),
    }
    code_key = {"cic1983": "1983", "cceo": "1990", "cic1917": "1917"}
    for table, row_id, code, canon in idx_rows:
        bucket = "c" if table == "cic1983_cceo" else "s"
        k = code_key[code]
        idx[k][str(canon)][bucket].append(row_id - 1)

    # Convert defaultdicts for JSON
    def freeze(d):
        return {canon: {k: v for k, v in sides.items() if v} for canon, sides in d.items()}

    return {
        "cceo": pack(cceo),
        "cic1917": pack(cic1917),
        "idx": {k: freeze(v) for k, v in idx.items()},
    }


def parse_query(s: str) -> tuple[int, str | None] | None:
    m = QUERY_RE.match(s.strip())
    if not m:
        return None
    return int(m.group(1)), (m.group(2).replace(" ", "") if m.group(2) else None)


def _itemize(text: str) -> list[tuple[int, str]]:
    """Split a source field into (canon, trailing typography) chunks."""
    if not text or text.strip() == "-":
        return []
    out: list[tuple[int, str]] = []
    for m in re.finditer(r"(\d+)((?:\s*-\s*\d+)?[^,]*?)(?=(?:,\s*\d+)|\s*$)", text):
        out.append((int(m.group(1)), m.group(0)))
    return out


def mentions_para(text: str, canon: int, para: str) -> bool:
    """True if this field's typography for `canon` includes paragraph `para`."""
    if not text:
        return False
    want = para.replace(" ", "")
    want_n = int(re.match(r"\d+", want).group(0))
    for n, chunk in _itemize(text):
        if n != canon:
            continue
        # § 1, §1, §§ 1-2, §§ 1 i 3, § 1,4
        for m in re.finditer(r"§+\s*(\d+)(?:\s*-\s*(\d+))?", chunk):
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            if a <= want_n <= b:
                return True
        # loose ",n" after this canon is a number, not a paragraph
    return False


def _uniq(seq: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for s in seq:
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


def lookup(data: dict, code: str, query: str) -> list[dict]:
    """Return result rows {y, c, e} (1917, 1983, CCEO texts, lists of strings)."""
    parsed = parse_query(query)
    if not parsed:
        return []
    canon, para = parsed
    key = {"1917": "1917", "1983": "1983", "1990": "1990"}[code]
    entry = data["idx"].get(key, {}).get(str(canon))
    if not entry:
        return []

    def rows_of(table_key: str, ids: list[int], field: int) -> list[list]:
        table = data[table_key]
        out = []
        for i in ids:
            if 0 <= i < len(table):
                row = table[i]
                if para and not mentions_para(row[field], canon, para):
                    continue
                out.append(row)
        return out

    cceo_ids = entry.get("c", [])
    s17_ids = entry.get("s", [])

    # Field in a packed row: 0 = cic1983 text, 1 = other text
    if code == "1983":
        cceo_rows = rows_of("cceo", cceo_ids, 0)
        s17_rows = rows_of("cic1917", s17_ids, 0)
        if para and not cceo_rows and not s17_rows:
            # no paragraph-level hit; fall back to the whole canon
            cceo_rows = rows_of("cceo", cceo_ids, 0) if False else [
                data["cceo"][i] for i in cceo_ids if 0 <= i < len(data["cceo"])
            ]
            s17_rows = [data["cic1917"][i] for i in s17_ids if 0 <= i < len(data["cic1917"])]
            para = None  # shown as a fallback in the UI
        # Group by the 1983 source text
        groups: dict[str, dict] = {}
        order: list[str] = []

        def grp(text: str) -> dict:
            if text not in groups:
                groups[text] = {"y": [], "c": [text], "e": []}
                order.append(text)
            return groups[text]

        for r in s17_rows:
            grp(r[0])["y"].append(r[1])
        for r in cceo_rows:
            grp(r[0])["e"].append(r[1])
        return [{"y": _uniq(groups[k]["y"]), "c": groups[k]["c"], "e": _uniq(groups[k]["e"])} for k in order]

    if code == "1990":
        cceo_rows = rows_of("cceo", cceo_ids, 1)
        if para and not cceo_rows:
            cceo_rows = [data["cceo"][i] for i in cceo_ids if 0 <= i < len(data["cceo"])]
        results = []
        for r in cceo_rows:
            cic1983_text, cceo_text = r[0], r[1]
            nums = []
            if r[2]:
                nums.append(int(r[2]))
            # also any 1983 canons listed in the text
            for n, _ in _itemize(cic1983_text):
                if n not in nums:
                    nums.append(n)
            y = []
            for n in nums:
                for i in data["idx"].get("1983", {}).get(str(n), {}).get("s", []):
                    if 0 <= i < len(data["cic1917"]):
                        y.append(data["cic1917"][i][1])
            results.append({"y": _uniq(y), "c": _uniq([cic1983_text]), "e": [cceo_text]})
        return _merge_identical(results)

    # 1917
    s17_rows = rows_of("cic1917", s17_ids, 1)
    if para and not s17_rows:
        s17_rows = [data["cic1917"][i] for i in s17_ids if 0 <= i < len(data["cic1917"])]
    results = []
    for r in s17_rows:
        cic1983_text, y_text = r[0], r[1]
        nums = []
        if r[2]:
            nums.append(int(r[2]))
        for n, _ in _itemize(cic1983_text):
            if n not in nums:
                nums.append(n)
        e = []
        for n in nums:
            for i in data["idx"].get("1983", {}).get(str(n), {}).get("c", []):
                if 0 <= i < len(data["cceo"]):
                    e.append(data["cceo"][i][1])
        results.append({"y": [y_text], "c": _uniq([cic1983_text]), "e": _uniq(e)})
    return _merge_identical(results)


def _merge_identical(rows: list[dict]) -> list[dict]:
    """Collapse rows that share the same 1983 typography."""
    groups: dict[tuple, dict] = {}
    order: list[tuple] = []
    for r in rows:
        key = (tuple(r["c"]),)
        if key not in groups:
            groups[key] = {"y": list(r["y"]), "c": list(r["c"]), "e": list(r["e"])}
            order.append(key)
        else:
            groups[key]["y"].extend(r["y"])
            groups[key]["e"].extend(r["e"])
    return [
        {"y": _uniq(groups[k]["y"]), "c": groups[k]["c"], "e": _uniq(groups[k]["e"])}
        for k in order
    ]


TEMPLATE = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Index — Canon concordance</title>
<style>
body{margin:0;padding:0;background:#f4f3f0;font-family:Georgia,"Times New Roman",serif;font-size:16px;line-height:1.4;color:#111}
h1{padding:1rem 1rem .35rem;margin:0;font-size:1.55em;font-weight:normal}
.note{margin:0 1rem 1rem;padding:.7em 1em;background:#fff;border-left:4px solid #8a6d3b;max-width:52em}
.note p{margin:0}
#bar{position:sticky;top:0;z-index:5;background:#fff;padding:.55em 1rem;border-bottom:1px solid #ccc;display:flex;flex-wrap:wrap;gap:.5em;align-items:center}
#bar label{font-size:.95em}
#code,#q,#clr{font-size:1em;font-family:inherit}
#q{padding:.3em .5em;width:22em;max-width:90vw}
#code,#clr{padding:.3em .5em}
#info{color:#555;font-size:.9em}
#out{margin:1rem;max-width:58em}
table{border-collapse:collapse;width:100%;background:#fff}
th,td{border:1px solid #ccc;padding:.4em .65em;vertical-align:top;text-align:left}
th{background:#ebe6dc;font-weight:bold}
td.hit{background:#fff8e0}
td .ref{display:block}
td .none{color:#777}
.hint{margin:0 0 .7em;color:#444;font-size:.95em}
.empty{margin:1.2em 0;color:#444}
@media print{#bar{position:static}body{background:#fff}td.hit{background:transparent}}
</style></head><body>
<h1>Index — Canon concordance</h1>
<div class="note"><p>Source: Matija Berljak, <i><a href="https://www.iuscangreg.it/tavolecomparative.php?lang=EN">Usporedni popis kanona</a></i>, in the Croatian edition of the Code of Canon Law, pp. 1086–1162.</p></div>
<div id="bar">
<label for="code">Code</label>
<select id="code" aria-label="Code">
<option value="1917">CIC 1917</option>
<option value="1983" selected>CIC 1983</option>
<option value="1990">CCEO</option>
</select>
<input id="q" type="search" placeholder="Canon number (e.g. 1095 or 1095 § 1)" autofocus aria-label="Canon number">
<button id="clr" type="button">Clear</button>
<span id="info"></span>
</div>
<div id="out"><p class="empty">Choose a code and enter a canon number. Correspondents between the 1917 code and the CCEO are given through the 1983 canon number. References are shown as Berljak printed them; “-” means there is no corresponding canon.</p></div>
<script>
var DATA = __DATA__;
function norm(s){return String(s||'').replace(/\s+/g,' ').trim();}
function parseQuery(s){
  var m = /^\s*(?:cc\.|canons?|cann?\.|c\.)?\s*(\d+)\s*(?:§+\s*(\d+(?:\s*-\s*\d+)?))?\s*$/i.exec(s);
  if(!m) return null;
  return {n: parseInt(m[1],10), p: m[2] ? m[2].replace(/\s+/g,'') : null};
}
function itemize(text){
  var out=[], re=/(\d+)((?:\s*-\s*\d+)?[^,]*?)(?=(?:,\s*\d+)|\s*$)/g, m;
  text=String(text||'');
  while((m=re.exec(text))) out.push({n:parseInt(m[1],10), chunk:m[0]});
  return out;
}
function mentionsPara(text, canon, para){
  if(!text) return false;
  var want=parseInt(para,10);
  var items=itemize(text);
  for(var i=0;i<items.length;i++){
    if(items[i].n!==canon) continue;
    var pr=/§+\s*(\d+)(?:\s*-\s*(\d+))?/g, m, chunk=items[i].chunk;
    while((m=pr.exec(chunk))){
      var a=parseInt(m[1],10), b=m[2]?parseInt(m[2],10):a;
      if(a<=want && want<=b) return true;
    }
  }
  return false;
}
function uniq(arr){
  var seen={}, out=[], i, s;
  for(i=0;i<arr.length;i++){ s=arr[i]; if(seen[s]) continue; seen[s]=1; out.push(s); }
  return out;
}
function rowsOf(table, ids, field, canon, para){
  var out=[], i, r;
  for(i=0;i<ids.length;i++){
    r=table[ids[i]];
    if(!r) continue;
    if(para && !mentionsPara(r[field], canon, para)) continue;
    out.push(r);
  }
  return out;
}
function allRows(table, ids){
  var out=[], i, r;
  for(i=0;i<ids.length;i++){ r=table[ids[i]]; if(r) out.push(r); }
  return out;
}
function through1983(nums, bucket){
  var out=[], i, j, ids, r, table = bucket==='c' ? DATA.cceo : DATA.cic1917;
  var field = 1; // the "other" text
  for(i=0;i<nums.length;i++){
    ids=(DATA.idx['1983'][String(nums[i])]||{})[bucket]||[];
    for(j=0;j<ids.length;j++){ r=table[ids[j]]; if(r) out.push(r[field]); }
  }
  return uniq(out);
}
function numsFrom1983(row){
  var nums=[], seen={}, items, i, n;
  if(row[2]){ nums.push(row[2]); seen[row[2]]=1; }
  items=itemize(row[0]);
  for(i=0;i<items.length;i++){ n=items[i].n; if(!seen[n]){ seen[n]=1; nums.push(n); } }
  return nums;
}
function mergeBy1983(rows){
  var map={}, order=[], i, r, k;
  for(i=0;i<rows.length;i++){
    r=rows[i]; k=r.c.join('\u0001');
    if(!map[k]){ map[k]={y:r.y.slice(), c:r.c.slice(), e:r.e.slice()}; order.push(k); }
    else { map[k].y=map[k].y.concat(r.y); map[k].e=map[k].e.concat(r.e); }
  }
  return order.map(function(k){ return {y:uniq(map[k].y), c:map[k].c, e:uniq(map[k].e)}; });
}
function lookup(code, query){
  var q=parseQuery(query);
  if(!q) return {ok:false, rows:[], fallback:false};
  var entry=(DATA.idx[code]||{})[String(q.n)];
  if(!entry) return {ok:true, rows:[], fallback:false};
  var para=q.p, fallback=false;
  var cIds=entry.c||[], sIds=entry.s||[];
  if(code==='1983'){
    var cRows=rowsOf(DATA.cceo,cIds,0,q.n,para);
    var sRows=rowsOf(DATA.cic1917,sIds,0,q.n,para);
    if(para && !cRows.length && !sRows.length){ cRows=allRows(DATA.cceo,cIds); sRows=allRows(DATA.cic1917,sIds); fallback=true; }
    var groups={}, order=[], i, r, g;
    function grp(t){ if(!groups[t]){ groups[t]={y:[],c:[t],e:[]}; order.push(t);} return groups[t]; }
    for(i=0;i<sRows.length;i++){ r=sRows[i]; grp(r[0]).y.push(r[1]); }
    for(i=0;i<cRows.length;i++){ r=cRows[i]; grp(r[0]).e.push(r[1]); }
    return {ok:true, rows:order.map(function(k){return {y:uniq(groups[k].y),c:groups[k].c,e:uniq(groups[k].e)};}), fallback:fallback};
  }
  if(code==='1990'){
    var rows=rowsOf(DATA.cceo,cIds,1,q.n,para);
    if(para && !rows.length){ rows=allRows(DATA.cceo,cIds); fallback=true; }
    var out=[], i, r;
    for(i=0;i<rows.length;i++){
      r=rows[i];
      out.push({y:through1983(numsFrom1983(r),'s'), c:uniq([r[0]]), e:[r[1]]});
    }
    return {ok:true, rows:mergeBy1983(out), fallback:fallback};
  }
  var rows=rowsOf(DATA.cic1917,sIds,1,q.n,para);
  if(para && !rows.length){ rows=allRows(DATA.cic1917,sIds); fallback=true; }
  var out=[], i, r;
  for(i=0;i<rows.length;i++){
    r=rows[i];
    out.push({y:[r[1]], c:uniq([r[0]]), e:through1983(numsFrom1983(r),'c')});
  }
  return {ok:true, rows:mergeBy1983(out), fallback:fallback};
}
function esc(s){
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}
function cell(refs, hit){
  var html='', i, t;
  if(!refs || !refs.length) return '<td'+(hit?' class="hit"':'')+'><span class="none">—</span></td>';
  for(i=0;i<refs.length;i++){
    t=refs[i];
    html += '<span class="ref">'+(t==='-'?'<span class="none">-</span>':esc(t))+'</span>';
  }
  return '<td'+(hit?' class="hit"':'')+'>'+html+'</td>';
}
function render(){
  var code=document.getElementById('code').value;
  var q=norm(document.getElementById('q').value);
  var info=document.getElementById('info');
  var out=document.getElementById('out');
  if(!q){
    info.textContent='';
    out.innerHTML='<p class="empty">Choose a code and enter a canon number. Correspondents between the 1917 code and the CCEO are given through the 1983 canon number. References are shown as Berljak printed them; “-” means there is no corresponding canon.</p>';
    return;
  }
  var res=lookup(code,q);
  if(!res.ok){ info.textContent=''; out.innerHTML='<p class="empty">Enter a canon number, for example 1095 or 1095 § 1.</p>'; return; }
  if(!res.rows.length){ info.textContent='No match'; out.innerHTML='<p class="empty">No correspondent is recorded for this canon in the tables.</p>'; return; }
  var n=res.rows.length;
  info.textContent=n+' match'+(n===1?'':'es');
  var html='';
  if(res.fallback) html+='<p class="hint">No exact paragraph match; showing the whole canon.</p>';
  if(code!=='1983') html+='<p class="hint">The other code is reached through the corresponding 1983 canon number.</p>';
  html+='<table><thead><tr><th>CIC 1917</th><th>CIC 1983</th><th>CCEO</th></tr></thead><tbody>';
  for(var i=0;i<res.rows.length;i++){
    var r=res.rows[i];
    html+='<tr>'+cell(r.y, code==='1917')+cell(r.c, code==='1983')+cell(r.e, code==='1990')+'</tr>';
  }
  html+='</tbody></table>';
  out.innerHTML=html;
}
var tm;
document.getElementById('q').addEventListener('input', function(){ clearTimeout(tm); tm=setTimeout(render, 120); });
document.getElementById('code').addEventListener('change', render);
document.getElementById('clr').addEventListener('click', function(){ document.getElementById('q').value=''; render(); document.getElementById('q').focus(); });
document.getElementById('q').addEventListener('keydown', function(e){ if(e.key==='Enter'){ clearTimeout(tm); render(); }});
</script>
</body></html>
'''


def generate(db_path: Path | None = None, out_path: Path | None = None) -> Path:
    db_path = Path(db_path or DB_PATH)
    out_path = Path(out_path or OUT_PATH)
    if not db_path.is_file():
        raise FileNotFoundError(db_path)
    data = load_data(db_path)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c")
    html = TEMPLATE.replace("__DATA__", payload)
    out_path.write_text(html, encoding="utf-8")
    return out_path


def _fmt(rows: list[dict]) -> str:
    parts = []
    for r in rows:
        parts.append(
            " | ".join(
                [
                    "1917: " + ("; ".join(r["y"]) or "—"),
                    "1983: " + ("; ".join(r["c"]) or "—"),
                    "CCEO: " + ("; ".join(r["e"]) or "—"),
                ]
            )
        )
    return " || ".join(parts) if parts else "(no match)"


def run_tests(data: dict) -> int:
    cases = [
        ("1983", "10", "1495", "11"),
        ("1983", "124", "931", None),
        ("1917", "7", None, "7"),
        ("1990", "1495", "1495", "11"),
    ]
    failed = 0
    print("HTML lookup tests:")
    for code, q, expect_e, expect_y in cases:
        rows = lookup(data, code, q)
        text = _fmt(rows)
        ok = True
        blob = text
        if expect_e and expect_e not in blob:
            ok = False
        if expect_y and expect_y not in blob:
            ok = False
        if code == "1917" and "361" not in blob:
            ok = False
        if not rows:
            ok = False
        print(f"  {'OK' if ok else 'FAIL'} {code} c. {q}: {text}")
        if not ok:
            failed += 1
    return failed


def main(argv: list[str]) -> int:
    out = generate()
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    if "--test" in argv or "-t" in argv:
        data = load_data(DB_PATH)
        failed = run_tests(data)
        return 1 if failed else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
