"""Tabella A remainder (pp 31-32, cols 9-12) -> src-b2/A.txt (pilot src format: #col/#h3/#can/plain 'NNNN § a, b').
Readers: Kraken lines (primary) + Tesseract words (second); rule: canons strictly increasing, 1950..2414."""
import json, re, sys, pathlib
W=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(W/'tools')); import b2_num as NUM
SEC=r'[5689S§s)\]$]'
def parse(t):
    t=t.replace('»','').replace('"','').strip()
    m=re.match(r'^(?:Can\.\s*)?(\d{4})\s*(?:'+SEC+r'\s?[.,]?\s*([\dIl][\dIl ,.\-]*))?',t)
    if not m: return None
    par=None
    if m[2]:
        par=[x for x in re.split(r'[,.\s\-]+',m[2].replace('I','1').replace('l','1')) if x]
        par=[x for x in par if x.isdigit() and 1<=int(x)<=9]
        par=sorted(set(par),key=int) or None
    return int(m[1]),par
def tess_words(p):
    d=json.loads((W/f'tess/p{p:03d}.json').read_text()); return d['L']+d.get('R',[])
def tread(tw,l):
    ws=[w for w in tw if w['y0']<l['y1'] and w['y1']>l['y0'] and w['x0']>=l['x0']-60 and w['x1']<=l['x1']+90]
    ws.sort(key=lambda w:w['x0']); return parse(' '.join(w['text'] for w in ws))
out=[]; prev=1949
for p,cols in ((31,(9,10)),(32,(11,12))):
    L=[l for l in json.loads((W/f'lines/p{p:03d}.json').read_text()) if l['y0']>500]
    tw=tess_words(p); xm=max(l['x1'] for l in L)
    if p==32: L=[l for l in L if l['y0']<1550]
    # split items holding two entries ('» 2122 § 1,2,3,4 » 2193')
    I=[]
    for l in L:
        parts=[x for x in re.split(r'\s(?=»)',l['text']) if x.strip()]
        for k,x in enumerate(parts):
            I.append(dict(l,text=x,x0=l['x0']+k*500) if k else dict(l,text=x))
    # 4 sub-columns per page
    edges=sorted(l['x0'] for l in I if l['text'].startswith('Can.') and l['y0']<1000)
    hy=[l['y0'] for l in I if 'LIBER' in l['text']]; hy=hy[0] if hy else 9e9
    def sub(l): return sum(1 for e in edges if l['x0']>=e-120)
    I.sort(key=lambda l:(True,True,0,0) if 'LIBER' in l['text'] else (sub(l)>2, l['y0']>hy and sub(l)>2, sub(l),l['y0']))
    half=None
    for l in I:
        t=l['text'].strip()
        if re.search(r'LIBER QUINTUS',t):
            out.append('#h3 5 – LIBER QUINTUS'); out.append('#can'); continue
        k=parse(t)
        if not k: continue
        h=cols[0] if sub(l)<=2 else cols[1]
        if h!=half: out.append(f'#col {h}'); half=h
        tk=tread(tw,l); c,par=k
        if not (prev<c<=2414) and tk and prev<tk[0]<=2414:
            NUM.log(p,h,'can.',str(c),str(tk[0]),'rules+tesseract (canon order)',0.85,t); c=tk[0]
        elif not (prev<c<=2414):
            NUM.log(p,h,'can.',str(c),str(c),'unresolved (canon out of order)',0.3,t)
        if par is None and tk and tk[1] and re.search(r'\d{4}\s*'+SEC,t):
            par=tk[1]; NUM.log(p,h,'§',t,' § '+', '.join(par),'tesseract (§ paragraphs)',0.8,t)
        elif par and tk and tk[0]==c and tk[1] and tk[1]!=par:
            NUM.log(p,h,'§',t,' § '+', '.join(par),'kraken (readers differ: tesseract '+', '.join(tk[1])+'; kraken kept)',0.6,t)
        elif par and re.search(r'\d{4}[5689S$)\]]',t):
            NUM.log(p,h,'§',t,' § '+', '.join(par),'rules (§ read as digit; split after 4-digit canon)',0.9,t)
        out.append(f'{c}'+(' § '+', '.join(par) if par else '')); prev=c
out+=['#h2 II – RELIQUI CANONES EORUMQUE PARAGRAPHI',
      '#p Omnes nituntur fontibus, qui in Codicis Iuris Canonici editione cum notis ad calcem paginarum appositis singillatim referuntur.']
# skip the '#can' opener: the LIBER QUINTUS heading opens the block; earlier part continues the pilot's LIBER QUARTUS
(W/'src-b2/A.txt').write_text('#can\n'+'\n'.join(out)+'\n')
af=W/'logs/b2-autoresolved.tsv'
if af.exists(): af.write_text(''.join(l for l in af.read_text().splitlines(True) if not l.startswith('A\t')))
NUM.save('A'); print(len(out))
