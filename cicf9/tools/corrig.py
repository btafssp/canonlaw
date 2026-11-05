"""Shared emendation rule for every CICF IX build (pilot and batches).
logs/emendations.tsv: col<TAB>printed<TAB>corrected<TAB>note   (one row per misprint)
APPLY=True  -> text shows the corrected form, a footnote 'Printed: …' at the spot, and a Corrigenda page.
APPLY=False -> text shows the print as is (no footnotes, no Corrigenda)."""
import pathlib, html
W=pathlib.Path(__file__).resolve().parent.parent
APPLY=True
def load():
    rows=[]
    f=W/'logs/emendations.tsv'
    for l in f.read_text().splitlines()[1:]:
        if l.strip():
            c,pr,co,*n=l.split('\t'); rows.append(dict(col=int(c),printed=pr,corrected=co,note=(n or [''])[0]))
    return rows
_N=[0]   # running footnote number (book.css prints it via attr(data-n))
def apply(text, col, rows):
    """replace printed->corrected (first occurrence) in a line belonging to column col; returns text with footnote span"""
    if not APPLY: return text
    for r in rows:
        if r['col']==col and r['printed'] in text and not r.get('used'):
            r['used']=True; _N[0]+=1
            fn=f'<span class="fn" data-n="{_N[0]}">Printed: {html.escape(r["printed"])}</span>'
            return text.replace(r['printed'], r['corrected']+fn, 1)
    return text
def corrigenda(rows, cols=None):
    rs=[r for r in rows if cols is None or r['col'] in cols]
    if not APPLY or not rs: return ''
    tr=''.join(f'<tr><td>{r["col"]}</td><td>{html.escape(r["printed"])}</td><td>{html.escape(r["corrected"])}</td></tr>' for r in sorted(rs,key=lambda r:r['col']))
    return f'<section class="corrig" style="string-set: rh \'CORRIGENDA\'"><h2>CORRIGENDA</h2><p class="editorial">Misprints of the original corrected in this edition. Each is also footnoted where it occurs.</p><table class="cg"><thead><tr><th>Col.</th><th>Printed</th><th>Corrected</th></tr></thead><tbody>{tr}</tbody></table></section>'
CSS='''.corrig{break-before:page}.corrig h2{text-align:center;letter-spacing:.15em}
.cg{border-collapse:collapse;margin:4mm auto;font-size:9.5pt}.cg th{font-weight:400;font-size:7.5pt;letter-spacing:.1em;border-bottom:.5pt solid #777;text-align:left;padding:0 6mm 1mm 0}.cg td{padding:.4mm 6mm .4mm 0;vertical-align:top}
.prov{text-decoration:underline dotted #b3171d;text-underline-offset:1.5pt}
.ent{padding-left:2.2em;text-indent:-2.2em;margin:0 0 .5mm;font-size:9.4pt;break-inside:avoid}
.sec-C{columns:2;column-gap:12mm}.sec-C .tabtitle{column-span:all}
.sec-C h3,.sec-C h4,.sec-B h3{text-align:center;font-weight:400;margin:3mm 0 1.5mm;break-after:avoid}
.note{font-size:8pt;line-height:1.2;margin:1mm 0}
'''
