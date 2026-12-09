#!/usr/bin/env python3
"""Build cceo-amendments.tsv and cceo-2026.tsv for gen_correspondence.py.

Reads the supplied 'multilingue' HTML files in ./sources (by default):
  sources/cceo-earlier-versions.html  CCEO, earlier versions (1990 text)
  sources/cceo-current.html           CCEO, current text (through Mutua concordia 2026)
  sources/cic-bookVI-2021.html        CIC Book VI as revised in 2021
(sources/cic-bookVI-pre2021.html and sources/cic1917-latin.docx are kept for reference;
they are not read by this script.)
concordances.db (Berljak, read-only) and book6-2021.tsv, and writes:

  cceo-amendments.tsv  every CCEO unit whose Latin or number changed 1990 -> current
  cceo-2026.tsv        CIC 1983 (2021) Book VI unit -> current CCEO unit(s)

Usage: python3 build_cceo_tables.py [--sources DIR]
"""
from __future__ import annotations
import csv, glob, html, re, sqlite3, sys
from functools import lru_cache
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
import gen_correspondence as G  # noqa: E402

# ------------------------------------------------------------ parsing the multilingue pages
def parse(f):
    raw = open(f, encoding='utf-8', errors='replace').read()
    raw = re.sub(r'<script.*?</script>|<style.*?</style>', '', raw, flags=re.S | re.I)
    labels = {}
    flat = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', raw)))
    for m in re.finditer(r"Can\. (\d+) in the (previous|current) version, (?:before|since) the (.*?) \((\d{4})\)", flat):
        labels[int(m.group(1))] = dict(acts=[(re.sub(r'\s+', ' ', m.group(3)).strip(), int(m.group(4)))])
    for m in re.finditer(r"<a name='c(\d+)'></a><br>Versions:(.*?)<tr><td class=", raw, re.S):
        seg = m.group(2)
        acts = re.findall(r"value='([^']+) \((\d{4})\)'", seg)
        b = re.search(r"<b>(?:<i>)?(.*?)(?:</i>)?\s*\((\d{4})\)</b>", seg)
        if b:
            acts.append((re.sub(r'<[^>]+>', '', b.group(1)).strip(), b.group(2)))
        labels[int(m.group(1))] = dict(acts=sorted({('m.p. ' + a.strip(), int(y)) for a, y in acts}, key=lambda x: x[1]))
    corr = []
    for m in re.finditer(r"<table class='corr'>(.*?)</table>", raw, re.S):
        for tr in re.findall(r'<tr.*?</tr>', m.group(1), re.S):
            cells = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', td))).strip()
                     for td in re.findall(r'<td.*?</td>', tr, re.S)]
            if len(cells) == 2:
                corr.append(cells)
    raw = re.sub(r"<table (?:class=.corr.|cellpadding='0')[^>]*>.*?</table>", '\n', raw, flags=re.S)
    t = html.unescape(re.sub(r'<[^>]+>', '\n', raw))
    L = [re.sub(r'\s+', ' ', l).strip() for l in t.split('\n') if l.strip()]
    canons = {}; cur = None; para = None; pending = None
    for l in L:
        mp = re.match(r'^Can\. (\d+) in the$', l)
        if mp:
            pending = int(mp.group(1))
        if cur is None and pending and pending not in canons and re.match(r'^§\s*\d+[\.:]', l):
            cur = pending; canons[cur] = {}; para = None   # source omits the "Can. N" heading (CCEO 126 current)
        m = re.match(r'^Can\. (\d+)$', l)
        if m:
            cur = int(m.group(1)); canons.setdefault(cur, {}); para = None; continue
        if l == 'Versions:':
            cur = None; continue
        if re.match(r'^Can\. \d+ in the$', l) or l in ('previous', 'current') or l.startswith('version, ') or re.match(r'^\(\d{4}\)$', l):
            continue
        if re.match(r'^(TITULUS|CAPUT|ARTICULUS|CANONES PRAELIMINARES|CODEX)\b', l):
            cur = None; continue
        if cur is None:
            continue
        if l.startswith('- '):
            l = l[2:]
        m = re.match(r'^§\s*(\d+)[\.:]\s*(.*)$', l)
        if m:
            para = int(m.group(1)); canons[cur][para] = m.group(2); continue
        if para is None:
            para = 0; canons[cur][0] = l; continue
        canons[cur][para] += ' ' + l
    for c in canons:
        for p in canons[c]:
            canons[c][p] = re.sub(r'(?<=[\.;:\]])\s+(?:[A-Z][A-Za-z ]{2,40}|\d{4})$', '', canons[c][p].strip())
    return canons, labels, corr

def norm(t):  # Latin for comparison: editorial [..] cross-references and spacing removed
    t = re.sub(r'\s*\[[^\]]*\]\s*', ' ', t)
    t = re.sub(r'\s+([\.;:,])', r'\1', re.sub(r'\s+', ' ', t)).strip().rstrip('.')
    return t

STOP = set('et vel aut in de ad ut qui quae quod a ab e ex cum non nisi est sunt sit si per pro eius eorum vero autem etiam tantum quoque firmo can cann n nn se sui sibi ne'.split())
def words(t): return re.findall(r'[a-z]+', norm(t).lower().replace('j', 'i').replace('v', 'u'))
@lru_cache(maxsize=None)
def bigr(t):
    w = words(t); return set(zip(w, w[1:]))
@lru_cache(maxsize=None)
def stems(t): return {w[:5] for w in words(t) if w not in STOP and len(w) > 2}
def sim(a, b):
    A, B = bigr(a), bigr(b); S, T = stems(a), stems(b)
    bg = len(A & B) / min(len(A), len(B)) if A and B else 0.0
    st = len(S & T) / min(len(S), len(T)) if S and T else 0.0
    return round(bg, 2), round(st, 2)

def item_text(text, n):
    for part in re.split(r'(?=\b\d+°\s)', text):
        if part.startswith(f'{n}°'):
            return part
    return text

def refl(c, p=0): return str(c) + (f' § {p}' if p else '')
def parse_cref(s):
    m = re.match(r'^(?:can\. )?(\d+)(?: §§? (\d+)(?:-(\d+))?)?$', s.strip())
    if not m: return None
    c = int(m.group(1)); a = int(m.group(2) or 0); b = int(m.group(3) or a)
    return c, list(range(a, b + 1)) if a else []

# ------------------------------------------------------------ CCEO 1990 -> current
def amendments(old, new, labels, corr):
    """Rows: (ref1990, ref_current, change, badge, acts, evidence). Only canons whose Latin or numbering changed."""
    rows = []
    mitis_old, mitis_new = set(), set()
    for a, b in corr:
        pa, pb = parse_cref(a), parse_cref(b)
        if pa: mitis_old.add(pa[0])
        if pb: mitis_new.add(pb[0])
    changed = set()
    for c in new:
        if set(old.get(c, {})) != set(new[c]) or any(norm(old[c].get(p, '')) != norm(new[c][p]) for p in new[c]):
            changed.add(c)
    unlabelled = sorted(changed - set(labels))
    if unlabelled:
        raise SystemExit(f'Latin changed but no version label in the source: {unlabelled}')
    def acts_of(c):
        a = labels[c]['acts']; return '; '.join(f'{n} ({y})' for n, y in a), 'rev. ' + ', '.join(str(y) for y in sorted({y for _, y in a}))
    for a, b in corr:   # renumbering tables printed in the source (Mitis et misericors, 2015)
        pa, pb = parse_cref(a), parse_cref(b)
        ref_a = refl(pa[0], pa[1][0]) if pa and pa[1] else (str(pa[0]) if pa else '')
        if pb and len(pb[1]) > 1: ref_b = f'{pb[0]} §§ {pb[1][0]}-{pb[1][-1]}'
        else: ref_b = refl(pb[0], pb[1][0]) if pb[1] else str(pb[0])
        acts, badge = acts_of(pb[0])
        ch = 'new' if not pa else ('renumbered, text changed' if ref_a != ref_b else 'text changed')
        rows.append((ref_a, ref_b, ch, badge, acts, 'table of correspondences printed in the CCEO multilingue file'))
    for c in sorted(changed - mitis_new):
        acts, badge = acts_of(c)
        o, n = old[c], new[c]
        cand = sorted(((sim(o[q], n[p]), q, p) for q in o for p in n), key=lambda x: (-x[0][0], -x[0][1]))
        match = {}; used = set()
        for (bg, st), q, p in cand:   # one-to-one, best Latin overlap first
            if p in match or q in used or not (bg >= 0.5 or st >= 0.7):
                continue
            match[p] = (q, bg, st); used.add(q)
        for p in sorted(n):
            if p not in match:
                rows.append(('', refl(c, p), 'new', badge, acts, 'no counterpart in the 1990 text')); continue
            q, bg, st = match[p]
            if norm(o[q]) == norm(n[p]):
                if q == p: rows.append((refl(c, q), refl(c, p), 'unchanged', '', acts, 'Latin identical'))
                else: rows.append((refl(c, q), refl(c, p), 'renumbered', badge, acts, 'Latin identical, paragraph number changed'))
            else:
                ch = 'text changed' if q == p else 'renumbered, text changed'
                rows.append((refl(c, q), refl(c, p), ch, badge, acts, f'Latin compared (word-pair overlap {bg}, word overlap {st})'))
        for q in sorted(set(o) - used):
            rows.append((refl(c, q), '', 'removed', badge, acts, 'no counterpart in the current text'))
    return rows, changed, mitis_old, mitis_new

# ------------------------------------------------------------ CIC 1983 (2021) -> current CCEO
def berljak_rows(db_path):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
    rows = conn.execute("SELECT cic1983, cceo FROM cic1983_cceo").fetchall()
    conn.close()
    return rows

def covers(items, o):
    c, p, n = o
    for it in items:
        if c in it['canons'] and (not it['paras'] or p == 0 or p in it['paras']) and (not it['nums'] or n == 0 or n in it['nums']):
            return True
    return False

def cceo_items(text):
    out = []
    for it in G.berljak_items(text):
        for c in it['canons']:
            out.append((c, sorted(it['paras'])))
    return out

def to_current(c, paras, amap, mitis_old):
    """CCEO 1990 canon (+ paragraphs) -> current units [(canon, para)], para 0 = whole canon."""
    res = []
    keys = [refl(c, p) for p in paras] if paras else [str(c)]
    for k in keys:
        hits = [r for r in amap if r[0] == k or (not paras and r[0].split(' §')[0] == str(c))]
        hits = [r for r in hits if r[1]]
        if not hits and c not in mitis_old:
            res.append((c, paras[keys.index(k)] if paras else 0)); continue
        for r in hits:
            pc = parse_cref(r[1])
            res += [(pc[0], p) for p in pc[1]] or [(pc[0], 0)]
    return res

R = 'read: same norm in both texts'
MANUAL: dict = {   # CIC 1983 (2021) ref -> [(current CCEO ref, evidence)], decided by reading the Latin of both
    '1321 § 2': [('1414 § 2', R + ' (imputability: dolus/culpa ~ deliberate / graviter culpabili omissione)')],
    '1321 § 4': [('1414 § 3', R + ' (presumption of imputability once the external violation is established)')],
    '1341': [('1402 § 1', R + ' (duty to start the penal procedure when pastoral means fail; CCEO § 1 added 2023)')],
    '1365': [('1436 § 2', R + ' (doctrine condemned / to be held definitively; Berljak pairs pre-2021 c. 1371, 1° with 1436 § 2)')],
    '1366': [('1436 § 3', R + ' (recourse against an act of the Roman Pontiff to the College of Bishops; CCEO § 3 added 2023)')],
    '1373': [('1447 § 1', R + ' (stirring up hatred or disobedience against the hierarch; Berljak pairs 1375 with 1447 § 2)')],
    '1379 § 3': [('1459 § 3', R + ' (attempted ordination of a woman; CCEO § 3 added 2023)')],
    '1388 § 2': [('1459 § 4', R + ' (approaching orders while bound by a censure or impediment, voluntarily concealed; CCEO § 4 added 2023)')],
}

def pairings(cic21, cc_old, cc_new, amap, mitis_old, b6, db_path):
    brow = [(G.berljak_items(a), b) for a, b in berljak_rows(db_path) if b.strip() != '-']
    allpar = [(c, p, t) for c, d in cc_new.items() for p, t in d.items()]
    out = []
    for u in b6['units']:
        c, p, n = u
        d = cic21[c]
        t = d.get(p) if p else (d.get(0) or ' '.join(d.values()))
        if n: t = item_text(t, n)
        lab = G.label(u)
        olds = b6['sources'].get(u, [])
        chain = {}   # current unit -> (old cic ref, cceo 1990 ref)
        for o in olds:
            for items, cceo in brow:
                if not covers(items, o): continue
                for cc, paras in cceo_items(cceo):
                    if cc not in cc_new: continue
                    for cu in to_current(cc, paras, amap, mitis_old):
                        units = [cu] if cu[1] or list(cc_new[cu[0]]) == [0] else [(cu[0], q) for q in cc_new[cu[0]]]
                        for x in units:
                            chain.setdefault(x, (G.label(o), refl(cc, paras[0]) if len(paras) == 1 else (f'{cc} §§ {paras[0]}-{paras[-1]}' if paras else str(cc))))
        spec = {x[0] for x, v in chain.items() if ' §' in v[1]}   # a canon cited with its paragraphs: drop whole-canon expansions
        chain = {x: v for x, v in chain.items() if x[0] not in spec or ' §' in v[1]}
        sc = {x: sim(t, cc_new[x[0]][x[1]]) for x in chain}
        picked = {x: ('Berljak (via pre-2021 CIC 1983) + Latin', 'verified') for x, (bg, st) in sc.items() if bg >= 0.3 or st >= 0.6}
        strong = [(sim(t, tt), (cc, pp)) for cc, pp, tt in allpar]
        strong = [(s, x) for s, x in strong if s[0] >= 0.5 and s[1] >= 0.5 and x not in picked]
        for s, x in strong:
            picked[x] = ('Latin: CCEO text as amended follows the CIC 2021 wording', 'verified (Latin, near-verbatim)')
            sc[x] = s
        if not picked and chain:   # Latin not decisive: keep Berljak's own granularity
            for cc in sorted({x[0] for x in chain}):
                xs = [x for x in chain if x[0] == cc]
                if any(' §' in chain[x][1] for x in xs) or len(xs) == 1:
                    for x in xs: picked[x] = ('Berljak (via pre-2021 CIC 1983); Latin not decisive', 'Berljak only')
                else:
                    picked[(cc, -1)] = ('Berljak (via pre-2021 CIC 1983), canon level; Latin not decisive', 'Berljak only')
        if lab in MANUAL:
            picked = {}
            for ref, ev in MANUAL[lab]:
                if ref == '-': continue
                pc = parse_cref(ref); picked[(pc[0], pc[1][0] if pc[1] else 0)] = (ev, 'verified (by reading)')
        if not picked:
            out.append(dict(cic=lab, old=', '.join(G.label(o) for o in olds), c90='', cur='-', ev='no CCEO correspondent found (Berljak: none; no Latin parallel)', st='none', sc=''))
        for x in sorted(picked):
            ev, st = picked[x]
            cur = str(x[0]) if x[1] in (0, -1) else refl(*x)
            ch = chain.get(x) or next((chain[y] for y in chain if y[0] == x[0]), ('', ''))
            s = sc.get(x)
            out.append(dict(cic=lab, old=', '.join(G.label(o) for o in olds), c90=ch[1], cur=cur, ev=ev, st=st,
                            sc='' if s is None else f'{s[0]}/{s[1]}'))
    return out

def main(argv):
    src = Path(argv[argv.index('--sources') + 1]) if '--sources' in argv else HERE / 'sources'
    named = {'old': 'cceo-earlier-versions.html', 'new': 'cceo-current.html', 'cic21': 'cic-bookVI-2021.html'}
    def g(which, prefix):   # clear names in sources/; fall back to the original hashed file names
        p = src / named[which]
        if p.exists():
            return str(p)
        hits = glob.glob(str(src / (prefix + '*.html')))
        if not hits:
            raise SystemExit(f'missing source: {p}')
        return hits[0]
    cc_old, _, _ = parse(g('old', '389d')); cc_new, labels, corr = parse(g('new', '4022'))
    cic21, _, _ = parse(g('cic21', '4821'))
    amap, changed, mitis_old, mitis_new = amendments(cc_old, cc_new, labels, corr)
    b6 = G.load_book6(G.TSV_PATH)
    prs = pairings(cic21, cc_old, cc_new, amap, mitis_old, b6, G.DB_PATH)
    with open(HERE / 'cceo-amendments.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['cceo_1990_ref', 'cceo_current_ref', 'change', 'badge', 'acts', 'evidence'])
        w.writerows(amap)
    with open(HERE / 'cceo-2026.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['cic2021_ref', 'pre2021_cic_ref', 'cceo_1990_ref', 'cceo_current_ref', 'evidence', 'status', 'latin_overlap'])
        for r in prs:
            w.writerow([r['cic'], r['old'], r['c90'], r['cur'], r['ev'], r['st'], r['sc']])
    return amap, prs

if __name__ == '__main__':
    main(sys.argv[1:])
