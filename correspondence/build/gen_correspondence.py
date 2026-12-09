#!/usr/bin/env python3
"""Generate "Tables of Correspondence of the Codes of Canon Law".

Reads concordances.db (read-only, Berljak data) and book6-2021.tsv (Book VI as
revised by Pascite gregem Dei, 2021) and writes a standalone HTML page with the
columns CIC 1917 | CIC 1983 | CIC 1983 (2021) | CCEO | CCEO 1990 (2026).

The CCEO 1990 (2026) column comes from cceo-amendments.tsv (every CCEO unit whose
Latin or number changed since 1990) and cceo-2026.tsv (CIC 1983 (2021) Book VI
unit -> current CCEO unit); both are written by build_cceo_tables.py.

It reuses the page template of gen_html.py (imported, never modified) and never
writes over "Index - Canon concordance.html".

Usage:
  python3 gen_correspondence.py              # writes the page in this folder
  python3 gen_correspondence.py --downloads  # also copies it to ~/Downloads
"""

from __future__ import annotations

import csv
import json
import re
import shutil
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True  # leave no __pycache__ beside the original files
import gen_html  # noqa: E402  (template and Berljak lookup logic, unchanged)

DB_PATH = HERE / "concordances.db"
TSV_PATH = HERE / "book6-2021.tsv"
AMEND_PATH = HERE / "cceo-amendments.tsv"
C26_PATH = HERE / "cceo-2026.tsv"
TITLE = "Tables of Correspondence of the Codes of Canon Law"
OUT_NAME = TITLE + ".html"
OUT_PATH = HERE / OUT_NAME
PROTECTED = {"Index - Canon concordance.html"}
BOOK6 = range(1311, 1400)


# ---------------------------------------------------------------- Berljak data
def load_data(db_path: Path) -> dict:
    """Same payload as gen_html.load_data, but the database is opened read-only."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
    cur = conn.cursor()
    cceo = cur.execute(
        "SELECT cic1983, cceo, cic1983_num, cic1983_num_to, cceo_num, cceo_num_to FROM cic1983_cceo"
    ).fetchall()
    cic1917 = cur.execute(
        "SELECT cic1983, cic1917, cic1983_num, cic1983_num_to, cic1917_num, cic1917_num_to FROM cic1983_cic1917"
    ).fetchall()
    idx_rows = cur.execute("SELECT table_name, row_id, code, canon FROM canon_index").fetchall()
    conn.close()
    idx: dict = {k: defaultdict(lambda: {"c": [], "s": []}) for k in ("1983", "1990", "1917")}
    code_key = {"cic1983": "1983", "cceo": "1990", "cic1917": "1917"}
    for table, row_id, code, canon in idx_rows:
        bucket = "c" if table == "cic1983_cceo" else "s"
        idx[code_key[code]][str(canon)][bucket].append(row_id - 1)
    freeze = lambda d: {c: {k: v for k, v in s.items() if v} for c, s in d.items()}  # noqa: E731
    return {
        "cceo": [list(r) for r in cceo],
        "cic1917": [list(r) for r in cic1917],
        "idx": {k: freeze(v) for k, v in idx.items()},
    }


# ---------------------------------------------------------------- Book VI data
REF_RE = re.compile(r"^(\d+)(?: § (\d+))?(?:, (\d+)°)?$")


def parse_ref(s: str) -> tuple[int, int, int]:
    m = REF_RE.match(s.strip())
    if not m:
        raise ValueError(f"bad reference in {TSV_PATH.name}: {s!r}")
    return int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)


def label(u: tuple[int, int, int]) -> str:
    c, p, n = u
    return str(c) + (f" § {p}" if p else "") + (f", {n}°" if n else "")


def key(u: tuple[int, int, int]) -> str:
    return "%d|%d|%d" % u


def load_book6(tsv_path: Path) -> dict:
    units: list = []              # revised units in canon order
    badge: dict = {}              # revised unit -> bool
    is_new: dict = {}
    sources: dict = defaultdict(list)   # revised unit -> old units
    targets: dict = defaultdict(list)   # old unit -> revised units
    notes: dict = defaultdict(list)     # unit key or "C<canon>" -> [(colour, text)]
    with open(tsv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            kind = row["kind"]
            if kind == "note":
                u = parse_ref(row["revised_ref"])
                k = ("C%d" % u[0]) if (u[1], u[2]) == (0, 0) else key(u)
                notes[k].append((row["note_colour"], row["note"]))
                continue
            u = parse_ref(row["revised_ref"])
            if u not in badge:
                units.append(u)
                badge[u] = row["badge"] == "yes"
                is_new[u] = False
            if kind == "new":
                is_new[u] = True
            elif kind == "pair":
                o = parse_ref(row["old_ref"])
                sources[u].append(o)
                targets[o].append(u)
            else:
                raise ValueError(f"unknown row kind {kind!r}")
    units.sort()
    return dict(units=units, badge=badge, is_new=is_new, sources=sources, targets=targets, notes=notes)


def berljak_items(text: str) -> list[dict]:
    """Split a Berljak 1983 field ("1335, 1352 § 1", "1323,2-7", "1336 § 1,5") into items."""
    items: list[dict] = []
    for piece in (p.strip() for p in str(text or "").split(",")):
        m = re.match(r"^(\d+)(?:\s*-\s*(\d+))?\s*(?:§§?\s*(\d+)(?:\s*-\s*(\d+))?)?$", piece)
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        if a < 100 and items:          # "1371, 2" / "1323,2-7": a number of the previous canon
            items[-1]["nums"].update(range(a, b + 1))
            continue
        paras = set(range(int(m.group(3)), int(m.group(4) or m.group(3)) + 1)) if m.group(3) else set()
        items.append(dict(canons=list(range(a, b + 1)), paras=paras, nums=set()))
    return items


def revised_targets(text: str, b6: dict, old_units_by_canon: dict) -> list:
    """Revised (2021) correspondents for a pre-2021 CIC 1983 field, as [[label, badge, [keys]], ...]."""
    tg: set = set()
    for it in berljak_items(text):
        for c in it["canons"]:
            if c not in BOOK6:
                continue
            units = old_units_by_canon.get(c, [])
            sel = [u for u in units if u[1] in it["paras"]] if it["paras"] else list(units)
            if not sel:
                sel = list(units)
            if it["nums"] and any(u[2] for u in sel):
                sel = [u for u in sel if u[2] == 0 or u[2] in it["nums"]] or sel
            for u in sel:
                tg.update(b6["targets"].get(u, []))
    out = []
    by_canon: dict = defaultdict(set)
    for u in tg:
        by_canon[u[0]].add(u)
    for c in sorted(by_canon):
        all_units = [u for u in b6["units"] if u[0] == c]
        if by_canon[c] == set(all_units):
            out.append([str(c), int(any(b6["badge"][u] for u in all_units)), [key(u) for u in all_units]])
        else:
            for u in sorted(by_canon[c]):
                out.append([label(u), int(b6["badge"][u]), [key(u)]])
    return out


def book6_payload(data: dict, b6: dict) -> dict:
    old_units_by_canon: dict = defaultdict(list)
    for o in sorted(b6["targets"]):
        old_units_by_canon[o[0]].append(o)
    texts = set()
    for table in ("cceo", "cic1917"):
        for row in data[table]:
            texts.add(row[0])
    texts.update(str(c) for c in BOOK6)
    rev = {}
    for t in sorted(texts):
        tg = revised_targets(t, b6, old_units_by_canon)
        if tg:
            rev[t] = tg
    units = {}
    for i, u in enumerate(b6["units"]):
        units[key(u)] = {
            "l": label(u),
            "b": int(b6["badge"][u]),
            "n": int(b6["is_new"][u]),
            "o": sorted({o[0] for o in b6["sources"].get(u, [])}),
            "i": i,
        }
    canons: dict = defaultdict(list)
    for u in b6["units"]:
        canons[str(u[0])].append(key(u))
    notes = {k: [list(n) for n in v] for k, v in sorted(b6["notes"].items())}
    return {"rev": rev, "units": units, "canons": dict(canons), "notes": notes}


# ---------------------------------------------------------------- CCEO 1990 (2026)
CREF_RE = re.compile(r"^(\d+)(?: §§? (\d+)(?:-(\d+))?)?$")


def cref_units(ref: str) -> list:
    m = CREF_RE.match(ref.strip())
    if not m:
        raise ValueError(f"bad CCEO reference: {ref!r}")
    c, a = int(m.group(1)), int(m.group(2) or 0)
    return [(c, p) for p in range(a, int(m.group(3) or a) + 1)] if a else [(c, 0)]


def cceo_payload(data: dict, b6: dict, amend_path: Path, c26_path: Path) -> dict:
    with open(amend_path, encoding="utf-8", newline="") as f:
        amend = list(csv.DictReader(f, delimiter="\t"))
    with open(c26_path, encoding="utf-8", newline="") as f:
        pairs = list(csv.DictReader(f, delimiter="\t"))
    ubadge: dict = {}          # "c|p" (current) -> [badge, acts]
    cbadge: dict = {}          # canon (current) -> [badge, acts]
    fwd: dict = defaultdict(list)   # 1990 ref -> current refs
    inv: dict = defaultdict(list)   # current ref -> 1990 refs
    touched90: set = set()
    for r in amend:
        o, n = r["cceo_1990_ref"], r["cceo_current_ref"]
        if o:
            touched90.add(int(o.split(" ")[0]))
            if n:
                fwd[o].append(n)
        if n:
            for u in cref_units(n):
                inv["%d|%d" % u].append(o)
                if r["badge"]:
                    ubadge["%d|%d" % u] = [r["badge"], r["acts"]]
                    cbadge[u[0]] = [r["badge"], r["acts"]]
    def badge_of(c: int, p: int) -> list:
        return ubadge.get("%d|%d" % (c, p)) or ([""] * 2 if p else cbadge.get(c, ["", ""]))
    # Berljak CCEO (1990) field -> current CCEO references
    e26: dict = {}
    for row in data["cceo"]:
        t = row[1]
        if t in e26 or not t or t.strip() == "-":
            continue
        items = []
        ranges = []
        for it in berljak_items(t):
            if len(it["canons"]) > 1:
                ranges.append(it["canons"])
                items.append(("R", it["canons"]))
                continue
            for c in it["canons"]:
                items.append((c, sorted(it["paras"])))
        if not items or not any(c in touched90 for c in (x for r in ranges for x in r)) and \
                not any(c in touched90 for c, _ in items if c != "R"):
            continue          # nothing amended: the current number equals the 1990 number (repeated on the page)
        out = []
        for c, paras in items:
            if c == "R":      # a range ("498-553"): keep it, and say which canons in it were amended
                lo, hi = paras[0], paras[-1]
                hit = [x for x in paras if x in touched90]
                note = "amended since 1990: " + "; ".join(f"{x} ({cbadge[x][1]})" for x in hit if x in cbadge)
                out.append([f"{lo}-{hi}", "rev. in part" if hit else "", note if hit else ""])
                continue
            if c not in touched90:
                out += [[f"{c} § {p}", "", ""] for p in paras] or [[str(c), "", ""]]
                continue
            if paras:
                for p in paras:
                    ref = f"{c} § {p}"
                    tg = fwd.get(ref)
                    if tg is None:      # paragraph dropped from the current text
                        out.append([ref, *cbadge.get(c, ["", ""])])
                    for n in tg or []:
                        u = cref_units(n)[0]
                        out.append([n, *(badge_of(*u) if " §" in n else cbadge.get(u[0], ["", ""]))])
                continue
            tg = [n for o, ns in fwd.items() if o.split(" ")[0] == str(c) for n in ns]
            if tg and all(n.split(" ")[0] == str(c) for n in tg):
                out.append([str(c), *cbadge.get(c, ["", ""])])
            else:
                for n in tg:
                    u = cref_units(n)[0]
                    out.append([n, *(badge_of(*u) if " §" in n else cbadge.get(u[0], ["", ""]))])
        seen = set()
        e26[t] = [x for x in out if not (x[0] in seen or seen.add(x[0]))]
    # CIC 1983 (2021) unit -> current CCEO units
    pair: dict = defaultdict(list)
    bycur: dict = defaultdict(list)   # current canon -> [[para, cic2021 key]]
    for r in pairs:
        u = parse_ref(r["cic2021_ref"])
        if r["cceo_current_ref"] == "-":
            pair.setdefault(key(u), [])
            continue
        for cu in cref_units(r["cceo_current_ref"]):
            b = badge_of(*cu)
            lbl = str(cu[0]) + (f" § {cu[1]}" if cu[1] else "")
            pair[key(u)].append([lbl, b[0], b[1]])
            bycur[str(cu[0])].append([cu[1], key(u)])
    inv_out = {k: sorted(set(v)) for k, v in inv.items()}
    return {"pair": dict(pair), "e": e26, "bycur": dict(bycur), "inv": inv_out,
            "canonBadge": {str(c): b for c, b in cbadge.items()}}


# ---------------------------------------------------------------- page
def build_template() -> str:
    t = gen_html.TEMPLATE

    def sub(old: str, new: str) -> None:
        nonlocal t
        if t.count(old) != 1:
            raise RuntimeError(f"template anchor not found exactly once: {old[:60]!r}")
        t = t.replace(old, new)

    sub("<title>Index — Canon concordance</title>", f"<title>{TITLE}</title>")
    sub("<h1>Index — Canon concordance</h1>", f"<h1>{TITLE}</h1>")
    sub(
        "pp. 1086–1162.</p></div>",
        "pp. 1086–1162.</p>\n<p style=\"margin-top:.4em\">Book VI as revised by Francis, Ap. Const. "
        "<i>Pascite gregem Dei</i> (23 May 2021), in force 8 Dec. 2021. Pairings of the pre-2021 and "
        "revised Book VI follow Msgr. Jason Gray’s comparison table (<i>Book VI Comparison</i>, updated "
        "20 Sept. 2022), checked against the Latin text.</p>\n<p style=\"margin-top:.4em\">CCEO 1990 (2026): the CCEO as amended through "
        "m.p. <i>Mutua concordia</i> (2026), compared with the 1990 text in the CCEO multilingue edition "
        "(current and earlier versions). Book VI rows pair the revised CIC canon with the CCEO as amended by "
        "<i>Vocare peccatores</i> (2023), through Berljak’s table and the Latin of both codes.</p></div>",
    )
    sub(
        '<option value="1983" selected>CIC 1983</option>',
        '<option value="1983" selected>CIC 1983</option>\n<option value="2021">CIC 1983 (2021)</option>',
    )
    sub('<option value="1990">CCEO</option>', '<option value="1990">CCEO</option>\n<option value="2026">CCEO 1990 (2026)</option>')
    sub(
        "@media print{",
        ".rev{display:inline-block;font-size:.72em;border:1px solid #9a9a9a;color:#444;background:#f3f1ec;"
        "padding:0 .35em;margin-left:.4em;border-radius:2px;vertical-align:1px;white-space:nowrap}\n"
        ".via{display:block;font-size:.82em;color:#666;font-style:italic;margin-top:.1em;white-space:nowrap}\n#out th{white-space:nowrap}\n"
        ".gn-green{display:block;color:#00af50;font-size:.92em;margin-top:.25em}\n"
        ".gn-blue{display:block;color:#2e5395;font-size:.92em;margin-top:.25em}\n"
        "@media print{",
    )
    sub("var DATA = __DATA__;", "var DATA = __DATA__;\nvar B6 = __B6__;\nvar C26 = __C26__;")
    intro_old = ("Correspondents between the 1917 code and the CCEO are given through the 1983 canon number. "
                 "References are shown as Berljak printed them; “-” means there is no corresponding canon.")
    intro_new = (intro_old + " The CIC 1983 (2021) column gives the correspondent in Book VI as revised in 2021; "
                 "“rev. 2021” marks a canon or paragraph whose number or text changed. "
                 "The CCEO 1990 (2026) column gives the CCEO as amended through 2026; “rev.” with a year marks "
                 "a CCEO canon or paragraph whose Latin or number changed since 1990.")
    if t.count(intro_old) != 2:
        raise RuntimeError("intro text anchor changed")
    t = t.replace(intro_old, intro_new)
    start = t.index("function render(){")
    end = t.index("var tm;")
    t = t[:start] + RENDER_JS + t[end:]
    return t


RENDER_JS = r"""function revTargets(texts){
  var out=[], seen={}, i, j, tg;
  for(i=0;i<texts.length;i++){
    tg=B6.rev[texts[i]]||[];
    for(j=0;j<tg.length;j++){ if(seen[tg[j][0]]) continue; seen[tg[j][0]]=1; out.push(tg[j]); }
  }
  return out;
}
function notesFor(keys, seen){
  var out=[], i, j, k, ns, c;
  var ks=keys.slice();
  for(i=0;i<keys.length;i++){ c='C'+keys[i].split('|')[0]; if(ks.indexOf(c)<0) ks.push(c); }
  for(i=0;i<ks.length;i++){
    k=ks[i]; ns=B6.notes[k]||[];
    for(j=0;j<ns.length;j++){ var id=k+'#'+j; if(seen[id]) continue; seen[id]=1; out.push(ns[j]); }
  }
  return out;
}
function refLine(lbl, badge){
  return '<span class="ref">'+esc(lbl)+(badge?' <span class="rev">rev. 2021</span>':'')+'</span>';
}
function viaLabel(t){
  var nums=String(t||'').match(/\d{3,}/g)||[];
  return '<span class="via">via pre-2021 '+(nums.length>1?'cc. ':'c. ')+esc(t)+'</span>';
}
function fill2021(targets, cTexts){
  // Outside Book VI the 2021 numbering is the same as CIC 1983: repeat the CIC 1983 references (no badge).
  // Only when CIC 1983 itself has no correspondent ("-") or is not recorded: "—".
  var out=targets.slice(), i, t, nums, k, allOut;
  for(i=0;cTexts && i<cTexts.length;i++){
    t=String(cTexts[i]||'').trim();
    if(!t || t==='-') continue;
    nums=(t.match(/\d+/g)||[]).filter(function(x){return x.length>=3;}).map(Number);
    allOut=nums.length>0 && nums.every(function(n){return n<1311 || n>1399;});
    if(!allOut) continue;
    if(out.some(function(o){return o[0]===t;})) continue;
    out.push([t, 0, []]);
  }
  return out;
}
function revCell(targets, hit, seen, greens, extra){
  var html='', i, ns, j;
  if(!targets.length) return '<td'+(hit?' class="hit"':'')+'><span class="none">—</span></td>';
  for(i=0;i<targets.length;i++){
    html+=refLine(targets[i][0], targets[i][1]);
    if(extra) html+=extra;
    ns=notesFor(targets[i][2], seen);
    for(j=0;j<ns.length;j++){
      if(ns[j][0]==='green') greens.push(ns[j][1]);
      else html+='<span class="gn-blue">'+esc(ns[j][1])+'</span>';
    }
  }
  return '<td'+(hit?' class="hit"':'')+'>'+html+'</td>';
}
function cellVia(refs, hit, via, greens){
  var html='', i, t, real=false;
  if(refs && refs.length){
    for(i=0;i<refs.length;i++){
      t=refs[i];
      if(t!=='-') real=true;
      html += '<span class="ref">'+(t==='-'?'<span class="none">-</span>':esc(t))+'</span>';
    }
    if(via && real) html+=via;
  } else html='<span class="none">—</span>';
  for(i=0;greens && i<greens.length;i++) html+='<span class="gn-green">'+esc(greens[i])+'</span>';
  return '<td'+(hit?' class="hit"':'')+'>'+html+'</td>';
}
function c26Ref(x){
  return '<span class="ref">'+esc(x[0])+(x[1]?' <span class="rev" title="'+esc(x[2])+'">'+esc(x[1])+'</span>':'')+'</span>';
}
function c26Items(tg, eTexts, newKey){
  var out=[], seen={}, i, j, k, ks=[], lst, any2021=false;
  if(newKey) ks=[newKey];
  for(i=0;tg && i<tg.length;i++) for(j=0;j<tg[i][2].length;j++) ks.push(tg[i][2][j]);
  if(ks.length){
    for(i=0;i<ks.length;i++){
      lst=C26.pair[ks[i]];
      if(lst===undefined) continue;
      any2021=true;
      for(j=0;j<lst.length;j++){ if(seen[lst[j][0]]) continue; seen[lst[j][0]]=1; out.push(lst[j]); }
    }
    if(any2021) return out.length?out:[['-','','']];
  }
  for(i=0;eTexts && i<eTexts.length;i++){
    k=eTexts[i];
    lst=C26.e[k]||[[k,'','']];
    for(j=0;j<lst.length;j++){ if(seen[lst[j][0]]) continue; seen[lst[j][0]]=1; out.push(lst[j]); }
  }
  return out;
}
function c26Cell(tg, eTexts, hit, newKey){
  var it=c26Items(tg, eTexts, newKey), html='', i;
  if(!it.length) html='<span class="none">—</span>';
  for(i=0;i<it.length;i++) html+=(it[i][0]==='-'?'<span class="ref"><span class="none">-</span></span>':c26Ref(it[i]));
  return '<td'+(hit?' class="hit"':'')+'>'+html+'</td>';
}
function inParas(unitKey, para){
  if(!para) return true;
  var p=parseInt(unitKey.split('|')[1],10), m=/^(\d+)(?:-(\d+))?$/.exec(para);
  if(!m) return false;
  var a=parseInt(m[1],10), b=m[2]?parseInt(m[2],10):a;
  return a<=p && p<=b;
}
function lookup2021(query){
  var q=parseQuery(query);
  if(!q) return {ok:false, rows:[], fallback:false};
  var keys=B6.canons[String(q.n)];
  if(!keys) return {ok:true, outside:true};
  var sel=keys.filter(function(k){return inParas(k,q.p);}), fallback=false;
  if(!sel.length){ sel=keys.slice(); fallback=true; }
  return lookup2021Keys(sel, fallback);
}
function lookup2021Keys(sel, fallback){
  var selSet={}, i, j, k, rows=[];
  for(i=0;i<sel.length;i++) selSet[sel[i]]=1;
  var olds=[];
  for(i=0;i<sel.length;i++){
    k=sel[i];
    if(B6.units[k].n) rows.push({newKey:k, ord:B6.units[k].i});
    for(j=0;j<B6.units[k].o.length;j++) if(olds.indexOf(B6.units[k].o[j])<0) olds.push(B6.units[k].o[j]);
  }
  olds.sort(function(a,b){return a-b;});
  var seenRow={};
  for(i=0;i<olds.length;i++){
    var res=lookup('1983', String(olds[i])), got=false;
    var cand=res.rows.slice();
    if(!cand.length) cand=[{y:[], c:[String(olds[i])], e:[]}];
    for(j=0;j<cand.length;j++){
      var r=cand[j], tg=revTargets(r.c), ord=1e9, hitKey=false, a, b;
      for(a=0;a<tg.length;a++) for(b=0;b<tg[a][2].length;b++){
        if(selSet[tg[a][2][b]]){ hitKey=true; ord=Math.min(ord, B6.units[tg[a][2][b]].i); }
      }
      if(!hitKey) continue;
      var rk=r.c.join('\u0001');
      if(seenRow[rk]) continue;
      seenRow[rk]=1; got=true;
      rows.push({row:r, tg:tg, ord:ord});
    }
  }
  rows.sort(function(a,b){return a.ord-b.ord;});
  return {ok:true, rows:rows, fallback:fallback};
}
function render(){
  var code=document.getElementById('code').value;
  var q=norm(document.getElementById('q').value);
  var info=document.getElementById('info');
  var out=document.getElementById('out');
  if(!q){
    info.textContent='';
    out.innerHTML='<p class="empty">Choose a code and enter a canon number. __INTRO__</p>';
    return;
  }
  var head='<table><thead><tr><th>CIC 1917</th><th>CIC 1983</th><th>CIC 1983 (2021)</th><th>CCEO</th><th>CCEO 1990 (2026)</th></tr></thead><tbody>';
  var html='', seen={}, i, r, greens, n, res, outside2021=false;
  if(code==='2026'){
    var q26=parseQuery(q);
    if(!q26){ info.textContent=''; out.innerHTML='<p class="empty">Enter a canon number, for example 1414 or 1414 § 1.</p>'; return; }
    var bc=C26.bycur[String(q26.n)];
    if(bc){
      var sel26=[], extra=[], fb=false, a, pk;
      var pick=function(pp){ var r=[]; for(a=0;a<bc.length;a++){ if(!pp || bc[a][0]===0 || inParas('x|'+bc[a][0], pp)) if(r.indexOf(bc[a][1])<0) r.push(bc[a][1]); } return r; };
      sel26=pick(q26.p);
      if(!sel26.length){ sel26=pick(null); fb=true; }
      var rr26=lookup2021Keys(sel26, fb);
      n=rr26.rows.length;
      info.textContent=n+' match'+(n===1?'':'es');
      if(fb) html+='<p class="hint">No exact paragraph match; showing the whole canon.</p>';
      html+='<p class="hint">The CIC columns are reached through the CIC 1983 (2021) correspondent; the 1917 code and the 1990 CCEO through the pre-2021 CIC 1983 canon.</p>';
      html+=head;
      for(i=0;i<rr26.rows.length;i++){
        var x26=rr26.rows[i];
        greens=[];
        if(x26.newKey){
          var u26=B6.units[x26.newKey];
          var c3n=revCell([[u26.l,u26.b,[x26.newKey]]], false, seen, greens, '<span class="via">new; no pre-2021 CIC 1983 correspondent</span>');
          html+='<tr>'+cellVia([], false, '', greens)+cellVia([], false, '', null)+c3n+cellVia([], false, '', null)+c26Cell(null, null, true, x26.newKey)+'</tr>';
        } else {
          var c3x=revCell(x26.tg, false, seen, greens, '');
          var via26=viaLabel(x26.row.c.join(', '));
          html+='<tr>'+cellVia(x26.row.y, false, via26, greens)+cellVia(x26.row.c, false, '', null)+c3x+cellVia(x26.row.e, false, via26, null)+c26Cell(x26.tg, x26.row.e, true, null)+'</tr>';
        }
      }
      html+='</tbody></table>';
      out.innerHTML=html;
      return;
    }
    var ck=String(q26.n)+'|'+(q26.p&&/^\d+$/.test(q26.p)?q26.p:'0');
    var oi, olds=C26.inv[ck] || (q26.p?null:C26.inv[String(q26.n)+'|0']);
    if(!olds){
      var any=[]; for(pk in C26.inv) if(pk.split('|')[0]===String(q26.n)) any=any.concat(C26.inv[pk]);
      if(any.length && !q26.p) olds=any;
    }
    if(olds){
      olds=olds.filter(function(o){return o;});
      if(!q26.p){ var oc=[]; for(oi=0;oi<olds.length;oi++){ var c0=olds[oi].split(' ')[0]; if(c0===String(q26.n)){ if(oc.indexOf(c0)<0) oc.push(c0); } else if(oc.indexOf(olds[oi])<0) oc.push(olds[oi]); } olds=oc; }
      var cb=C26.canonBadge[String(q26.n)];
      if(!olds.length){ info.textContent='No match'; out.innerHTML='<p class="empty">CCEO c. '+esc(q)+' is new'+(cb?' ('+esc(cb[1])+')':'')+'; it has no 1990 counterpart and no correspondent is recorded in the tables.</p>'; return; }
      var merged=[], seenR={}, rj, ro;
      for(oi=0;oi<olds.length;oi++){
        ro=lookup('1990', olds[oi]);
        for(rj=0;rj<ro.rows.length;rj++){ var kk=ro.rows[rj].c.join('|')+'#'+ro.rows[rj].e.join('|'); if(seenR[kk]) continue; seenR[kk]=1; merged.push(ro.rows[rj]); }
      }
      html+='<p class="hint">CCEO 1990 (2026) c. '+esc(q)+' corresponds to 1990 c. '+esc(olds.join(', '))+'; showing its correspondents.</p>';
      res={ok:true, rows:merged, fallback:false};
    } else {
      html+='<p class="hint">This CCEO canon was not amended after 1990; its number is unchanged. Showing CCEO.</p>';
      res=lookup('1990', q);
    }
    code='2026';
  }
  if(code==='2021'){
    var rr=lookup2021(q);
    if(!rr.ok){ info.textContent=''; out.innerHTML='<p class="empty">Enter a canon number, for example 1095 or 1095 § 1.</p>'; return; }
    if(!rr.outside){
      if(!rr.rows.length){ info.textContent='No match'; out.innerHTML='<p class="empty">No correspondent is recorded for this canon in the tables.</p>'; return; }
      n=rr.rows.length;
      info.textContent=n+' match'+(n===1?'':'es');
      if(rr.fallback) html+='<p class="hint">No exact paragraph match; showing the whole canon.</p>';
      html+='<p class="hint">The 1917 code and the CCEO are reached through the pre-2021 CIC 1983 canon.</p>';
      html+=head;
      for(i=0;i<rr.rows.length;i++){
        var x=rr.rows[i];
        greens=[];
        if(x.newKey){
          var u=B6.units[x.newKey];
          var c3=revCell([[u.l,u.b,[x.newKey]]], true, seen, greens, '<span class="via">new; no pre-2021 CIC 1983 correspondent</span>');
          html+='<tr>'+cellVia([], false, '', greens)+cellVia([], false, '', null)+c3+cellVia([], false, '', null)+c26Cell(null, null, false, x.newKey)+'</tr>';
        } else {
          var c3b=revCell(x.tg, true, seen, greens, '');
          var via=viaLabel(x.row.c.join(', '));
          html+='<tr>'+cellVia(x.row.y, false, via, greens)+cellVia(x.row.c, false, '', null)+c3b+cellVia(x.row.e, false, via, null)+c26Cell(x.tg, x.row.e, false, null)+'</tr>';
        }
      }
      html+='</tbody></table>';
      out.innerHTML=html;
      return;
    }
    code='1983'; outside2021=true;
    html+='<p class="hint">Outside Book VI the 1983 numbering is unchanged.</p>';
  }
  if(code!=='2026') res=lookup(code,q);
  if(!res.ok){ info.textContent=''; out.innerHTML='<p class="empty">Enter a canon number, for example 1095 or 1095 § 1.</p>'; return; }
  if(!res.rows.length){ info.textContent='No match'; out.innerHTML='<p class="empty">No correspondent is recorded for this canon in the tables.</p>'; return; }
  n=res.rows.length;
  info.textContent=n+' match'+(n===1?'':'es');
  if(res.fallback) html+='<p class="hint">No exact paragraph match; showing the whole canon.</p>';
  if(code!=='1983') html+='<p class="hint">The other code is reached through the corresponding 1983 canon number.</p>';
  html+=head;
  for(i=0;i<res.rows.length;i++){
    r=res.rows[i];
    greens=[];
    var tgc=revTargets(r.c);
    var c3c=revCell(fill2021(tgc, r.c), code==='2021' || outside2021, seen, greens, '');
    html+='<tr>'+cellVia(r.y, code==='1917', '', greens)+cellVia(r.c, code==='1983' && !outside2021, '', null)+c3c+cellVia(r.e, code==='1990', '', null)+c26Cell(tgc, r.e, code==='2026', null)+'</tr>';
  }
  html+='</tbody></table>';
  out.innerHTML=html;
}
"""


def generate(db_path: Path = DB_PATH, tsv_path: Path = TSV_PATH, out_path: Path = OUT_PATH,
             amend_path: Path = AMEND_PATH, c26_path: Path = C26_PATH) -> Path:
    if Path(out_path).name in PROTECTED:
        raise SystemExit(f"refusing to overwrite {out_path}")
    data = load_data(db_path)
    b6raw = load_book6(tsv_path)
    b6 = book6_payload(data, b6raw)
    c26 = cceo_payload(data, b6raw, amend_path, c26_path)
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")  # noqa: E731
    t = build_template()
    intro = ("Correspondents between the 1917 code and the CCEO are given through the 1983 canon number. "
             "References are shown as Berljak printed them; “-” means there is no corresponding canon. "
             "The CIC 1983 (2021) column gives the correspondent in Book VI as revised in 2021; "
             "“rev. 2021” marks a canon or paragraph whose number or text changed. "
             "The CCEO 1990 (2026) column gives the CCEO as amended through 2026; “rev.” with a year marks "
             "a CCEO canon or paragraph whose Latin or number changed since 1990.")
    t = t.replace("__INTRO__", intro)
    html = t.replace("__DATA__", dump(data)).replace("__B6__", dump(b6)).replace("__C26__", dump(c26))
    Path(out_path).write_text(html, encoding="utf-8")
    return Path(out_path)


def main(argv: list[str]) -> int:
    out = generate()
    print(out)
    if "--downloads" in argv:
        dest = Path.home() / "Downloads" / OUT_NAME
        if dest.name in PROTECTED:
            raise SystemExit("refusing to overwrite a protected file")
        shutil.copyfile(out, dest)
        print(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
