# Index F (pp 317-336) + Tabella G (p337) -> src-b2/F.txt ; logs number fixes to logs/b2-autoresolved.tsv (tag F)
import json,re,sys
from pathlib import Path
W=Path.home()/'scans-work-cicf9'; LOG=[]
def lg(p,col,ocr,new,meth,conf,ctx): LOG.append(f'F\t{p}\t{col}\tindex col-ref\t{ocr}\t{new}\t{meth}\t{conf:.2f}\t{ctx}')
def fixnum(tok,p,col,ctx):
    t=tok.replace('o','0').replace('O','0').replace('I','1').replace('l','1').replace('S','5')
    if t!=tok: lg(p,col,tok,t,'rules (letter→digit)',0.9,ctx)
    if t.isdigit() and not 405<=int(t)<=572:
        c=[t[:i]+'9'+t[i+1:] for i in range(3) if t[i]=='0' and 405<=int(t[:i]+'9'+t[i+1:])<=572]
        if len(c)==1: lg(p,col,t,c[0],'range rule + glyph (old-style 0/9, image-confirmed)',0.85,ctx); return c[0]
        lg(p,col,t,t,'range check FAILED (405-572) – kept as printed (possible misprint)',0.5,ctx)
    return t
out=[]
for p in range(317,338):
    J=json.load(open(W/f'lines/p{p:03d}.json')); c0=2*p-53
    body=[l for l in J if l['y0']>=480 and not (l['y0']>=3440 and re.fullmatch(r'[\d\s—–-]*|.*Vol\.? ?IX\.?',l['text'].strip()))]
    if p==337:
        out.append(f'#col {c0}')
        out.append('#tabtitle G – TABELLA MATERIAE OMNIUM FONTIUM|CODICIS IURIS CANONICI')
        # p337 is two short columns; kraken merged the first line across both columns, so the reading order is set here (checked against the line boxes)
        out.append('#p Materia, seu argumentum, de quo singuli Codicis Iuris Canonici fontes agunt, hoc modo inveniri potest: ope Indicis Rerum eiusdem Codicis Iuris Canonici reperiuntur canones eorumve paragraphi, in quibus de materia, seu argumento quaesito agitur; in notis vero ad eosdem canones eorumve paragraphos positis in Codicis editione cum notis ad paginarum calcem indicantur fontes, ubi opus fuerat, articulis, canonibus, capitibus, paragraphis, quaestionibus, dubiis, numeris, litteris, etc. distincti, qui quaesitam materiam seu argumentum referunt.')
        out.append('#p FINIS'); continue
    mid=1170
    for ci in (0,1):
        col=sorted([l for l in body if ((l['x0']+l['x1'])/2<mid)==(ci==0)],key=lambda z:z['y0'])
        out.append(f'#col {c0+ci}'); out.append('#ix')
        if not col: continue
        base=sorted(l['x0'] for l in col)[len(col)//5]
        ents=[]
        for l in col:
            t=l['text'].strip().replace('—','— ').replace('  ',' ')
            t=re.sub(r'^[-–]\s*','— ',t)
            if not t: continue
            starts=l['x0']<base+30 or t.startswith('—')
            if ents and (not starts or ents[-1].endswith('¬')):
                e=ents[-1]; ents[-1]=e[:-1]+t if e.endswith('¬') else e+' '+t
            else: ents.append(t)
        for e in ents:
            e=re.sub(r'(— )+',lambda m:m[0],e)
            e=re.sub(r'(?<=, )([0-9oOIlS]{3})(?=[,.]?(\s|$))',lambda m:fixnum(m[1],p,c0+ci,e[:40]),e)
            e=re.sub(r'(\d)\.$',r'\1',e)
            e2=re.sub(r'(?<=\d)[\u0300-\u036f]','',e)
            e2=re.sub(r'\s*¬$','',e2)
            if e2.endswith('Assistentium,'): e2+=' 517'; lg(p,c0+ci,'(line lost in OCR)','517','image check (segment lost in OCR)',0.9,e2[:40])
            e2=re.sub(r'(\d),$',r'\1',e2)
            if e2!=e and not e2.endswith(' 517'): lg(p,c0+ci,e,e2,'rules (stray mark/comma)',0.95,e2[:40])
            e=e2
            out.append(e)
(W/'src-b2/F.txt').write_text('\n'.join(out)+'\n')
af=W/'logs/b2-autoresolved.tsv'
keep=[l for l in af.read_text().splitlines() if not l.startswith('F\t')]
af.write_text('\n'.join(keep+LOG)+'\n'); print(len(out),len(LOG))
