"""CICF IX full clean-text volume: batch 1 + batch 2 rebuilt as one book from the corrected sources.
Order: Prolegomena, Index Tabellarum (src-b1 + src-b2 TOC), Tab. A, Tab. B 13-328, Tab. C, D, E, Index F, Tab. G, one Corrigenda.
usage: ~/.venvs/kraken/bin/python tools/build_full.py OUT.pdf"""
import sys, re, pathlib, importlib.util
W=pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0,str(W/'tools'))
def mod(n):
    s=importlib.util.spec_from_file_location(n,W/f'tools/{n}.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
b1=mod('build_b1'); b2=mod('build_b2'); import corrig
t1=b1.toc(); t2=b2.toc()
toc=t1[:-len('</section>')]+t2.split('>',1)[1]          # one continuous Index Tabellarum
TITLE=(W/'tools/title.html').read_text().replace('Clean-text edition (pilot)','Clean-text edition (complete volume)').replace('Original column numbers (and page numbers of the Prolegomena) are given in the margin in red.','Original column numbers are given in the page header, odd column left and even column right, as in the original.')
TCSS=''.join(l+'\n' for l in (W/'tools/book.css').read_text().splitlines()[8:32] if not l.startswith(('@page :footnote','html')))
TCSS+='.sc{font-variant:small-caps}.til{position:relative;display:inline-block}.til::after{content:"˜";position:absolute;left:0;right:0;text-align:center;top:.03em;font-size:1.15em;line-height:1;font-variant:normal}'
TCSS+='@page :nth(1 of prol){counter-reset:page 5}'

# Tab. G (last page): col. 621 left, col. 622 right, FINIS centred, italics as in Gallica p337
G_OLD=re.compile(r'<div class="cm">col\. 621</div><div class="mc">.*?</div></div></section>',re.S)
it=lambda w:' '.join(f'<i>{x}</i>' if x.rstrip(',') in ('articulis','canonibus','capitibus','paragraphis','quaestionibus','dubiis','numeris','litteris') and not x.endswith(',') else (f'<i>{x[:-1]}</i>,' if x.rstrip(',') in ('articulis','canonibus','capitibus','paragraphis','quaestionibus','dubiis','numeris','litteris') else x) for x in w.split(' '))
G621='Materia, seu argumentum, de quo singuli Codicis Iuris Canonici fontes agunt, hoc modo inveniri potest: ope Indicis Rerum eiusdem Codicis Iuris Canonici reperiuntur canones eorumve paragraphi, in quibus de materia, seu argumento quaesito agitur; in notis vero ad eosdem canones eorumve'
G622='paragraphos positis in Codicis editione cum notis ad paginarum calcem indicantur fontes, ubi opus fuerat, articulis, canonibus, capitibus, paragraphis, quaestionibus, dubiis, numeris, litteris, etc. distincti, qui quaesitam materiam seu argumentum referunt.'
G_NEW=(f'<div class="gcols"><div class="gc gl"><div class="cm gcm">col. 621</div><p class="t pp gp">{G621}</p></div>'
       f'<div class="gc gr"><div class="cm gcm">col. 622</div><p class="t pp gp gp2">{it(G622)}</p></div></div>'
       '<p class="finis">FINIS</p></div></section>')
GCSS='.gcols{display:flex;margin-top:4mm}.gc{flex:1 1 0;padding:0 4.5mm}.gl{padding-left:0}.gr{padding-right:0;border-left:.4pt solid #555}.gcm{text-align:right}.gl .gcm{text-align:left}.gp{text-align:justify}.gp2{text-indent:0}.finis{text-align:center;letter-spacing:.2em;font-size:11pt;margin-top:45mm}'

# Tab. E title page (Gallica p277): col. 501 = left column (items 1-2), col. 502 = right column (items 3-4)
E_OLD=re.compile(r'<div class="mc"><div class="cm">col\. 501</div>\s*<div class="keep">(.*?)<div class="cm cb">col\. 502</div></div>\s*<div class="keep">(.*?)</div></div></div>',re.S)
E_NEW=lambda m:f'<div class="gcols"><div class="gc gl"><div class="cm">col. 501</div>{m[1]}</div><div class="gc gr"><div class="cm">col. 502</div>{m[2]}</div></div></div>'
body=[TITLE, b1.prol(), toc,
      b2.pilot('A',b2.PILOTSRC['A']),
      b1.table('B',None), b2.table('B',None),
      b1.table('C',None),
      b2.pilot('D',b2.PILOTSRC['D']), E_OLD.sub(E_NEW,b2.pilot('E',b2.PILOTSRC['E']),1), G_OLD.sub(lambda m:G_NEW,b2.pilot('F',b2.PILOTSRC['F']),1)]
c1=set(range(13,141))|set(range(329,405))
rows=[r for r in b1.EMR if r['col'] in c1]+b2.EMR
body.append(corrig.corrigenda(rows,None).replace("string-set: rh 'CORRIGENDA'","string-set: rhl 'Corrigenda', rhr 'Corrigenda', cl '', cr ''"))
css=b1.CSS.replace('@page :first{counter-reset:page 5}','').replace('@page :nth(1 of tabB){counter-reset:page 1}','')+b2.CSS.replace('.tab.sec-A{page:tabB}','.tab.sec-A{page:tabA}').replace('@page :nth(1 of tabB)','@page :nth(1 of tabA)')
doc=f'<!doctype html><html lang="la"><head><meta charset="utf-8"><style>{b1.FONTS}{corrig.CSS.split(".prov")[0]}{css}{TCSS}{GCSS}</style></head><body>{"".join(body)}</body></html>'
import paginate; doc=paginate.apply(doc).replace('</style>',paginate.CSS+'</style>',1)
doc=doc.replace('<br>',' <br>').replace('<br/>',' <br/>')   # PDF bookmarks: keep a space where headings break lines
import os
if os.environ.get('DUMP'): open(os.environ['DUMP'],'w').write(doc)
from weasyprint import HTML
HTML(string=doc,base_url=str(W)).write_pdf(sys.argv[1]); print('wrote',sys.argv[1],'corrigenda',len(rows))
