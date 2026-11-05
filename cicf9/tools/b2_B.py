"""Tabella B (cols 141-328, pp 97-190) -> src-b2/B.txt, fully automated.
Refs: b2_refs.resolve_list (both readers + rules + cross-ref + glyph). Labels: N. sequence.
Every non-trivial decision -> logs/b2-autoresolved.tsv (via b2_num.log/save)."""
import json,re,sys,pathlib,subprocess
W=pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0,str(W/'tools'))
import b2_refs as R, b2_glyph as G, b2_num as NUM
from b2_resolve import split_can, norm_label
STAMP=re.compile(r'^\W*\d*\s*[-–—]\s*Vol\.\s*IX\.?\s*$|BIBLIOTH|FACUL|CANGN|CANONIQ|DROIT C|INST[IH]T|PA[RE]IS')
REFLIKE=re.compile(r'^[\d§SIl ,;.:/})]{6,}$')
def isref(t):
    t=t.strip(); d=sum(c.isdigit() for c in t)
    t=re.sub(r'^[§S$]\s?(?=\d)','',t)
    return bool(t) and t[0].isdigit() and (';' in t or len(t)<=12) and d>=0.45*len(t.replace(' ',''))
def glyph_for(p,boxes):
    if not boxes: return lambda *a: None
    def g(i,tok,di,cands):
        r=G.decide(p,[[b[0],b[1],b[2],b[3]] for b in boxes],tok,di,cands)
        return r[0] if r else None
    return g
def fixlab(e):
    l=e.get('label') or ''
    m=re.match(r'(N\. ?)([\dcoOlISs]+)',l)
    if m and any(c.isdigit() for c in m[2]):
        d=m[2].translate(str.maketrans('coOlISs','0001155'))
        if d!=m[2]: NUM.log(e['p'],e.get('col',''),'N.',m[2],d,'rules (letter-for-digit in N. label)',0.9,l[:40])
        e['label']='N. '+d+l[m.end():]
EMEND=[]   # (col, printed, corrected, note) -> logs/emendations-b2.tsv ; src marks the spot with '‡'
def nlab(e):
    if e.get('nfix'): return e['nfix']
    m=re.match(r'N\. (\d+)',e.get('label') or ''); return int(m[1]) if m else None
def collect(pages):
    """flat item list: ('p',n) ('col',n) ('h',text) ('e',ent); continuation lines merged into previous entry"""
    it=[]; last=None
    for p in pages:
        d=json.load(open(W/f'b2/p{p:03d}.json')); it.append(['p',p])
        for e in d['ents']:
            if e['t']=='col': it.append(['col',e['n']]); continue
            if e['t'] in('h','note'):
                t=e['text'].strip()
                if STAMP.search(t) or not t: continue
                if last is not None and isref(t):
                    last['kr']+=' '+t; last['ts']+=' '+t; last['boxes']=None; last['merged']=1; continue
                it.append(['h',t,p]); continue
            e=dict(e,p=p)
            SPL=re.compile(r'\s(?=N[.,] ?\d{1,4}\s*[—–-]\s*c?an)')
            if SPL.search(e['kr']):          # two entries read as one line
                a,b=SPL.split(e['kr'],1); m=re.match(r'N[.,] ?(\d+)',b)
                ta=e['ts']; tb=''
                mt=re.search(r'\s[^\s]{0,3}\s?'+m[1]+r'\s*[—–-]',e['ts'])
                if mt: ta,tb=e['ts'][:mt.start()],e['ts'][mt.start():]
                ml=re.match(r'\s*N[.,] ?(\d+)\s*[—–-]\s*',a)
                e1=dict(e,kr=a,ts=ta,boxes=None,label=('N. '+ml[1]) if ml else ''); fixlab(e1)
                if ml and m[1] in ta[:12] and ml[1] not in ta[:12]: e1['ts']=''; ta=''
                if last is not None and nlab(e1) is None and isref(a): last['kr']+=' '+a; last['ts']+=' '+ta; last['boxes']=None
                else: it.append(['e',e1])
                e=dict(e,kr=b,ts=tb or e['ts'],boxes=None,label='N. '+m[1])
                NUM.log(p,e.get('col',''),'layout','two entries on one OCR line','split at N. '+m[1],'layout (entry split)',0.9,'')
            fixlab(e)
            if nlab(e) is None and last is not None and isref(e['kr']):
                last['kr']+=' '+e['kr']; last['ts']+=' '+e['ts']; last['boxes']=None; last['merged']=1; continue
            it.append(['e',e]); last=e
    return it
def reorder(it):
    """within a page, if N. labels are out of order (spanning-heading bands), stable-sort blocks by N."""
    out=[]; i=0
    while i<len(it):
        if it[i][0]!='p': out.append(it[i]); i+=1; continue
        j=i+1
        while j<len(it) and it[j][0]!='p': j+=1
        pg=it[i+1:j]; blocks=[]; cur=[]
        for x in pg:
            cur.append(x)
            if x[0]=='e': blocks.append(cur); cur=[]
        ns=[nlab(b[-1][1]) for b in blocks]
        for q in range(1,len(ns)-1):     # interior label that breaks a +1 run: one-digit misread or misprint
            a_,n,b_=ns[q-1],ns[q],ns[q+1]
            if None in (a_,n,b_) or a_+2!=b_ or n==a_+1: continue
            w=str(a_+1)
            if len(w)==len(str(n)) and sum(x!=y for x,y in zip(w,str(n)))==1:
                e=blocks[q][-1][1]; di=[k for k,(x,y) in enumerate(zip(str(n),w)) if x!=y][0]
                g=None
                if e.get('boxes'):
                    r=G.decide(e['p'],[[b[0],b[1],b[2],b[3]] for b in e['boxes']],str(n),di,(str(n)[di],w[di])); g=r and r[0]
                tsn=re.findall(r'\d+',e['ts'][:12]); tsn=tsn and tsn[0]
                if g==str(n)[di] and tsn!=w:
                    NUM.log(e['p'],e.get('col',''),'N.',str(n),w,'misprint (N. sequence; both readers and glyph shape confirm printed '+str(n)+')',0.9,e['label'][:40])
                    EMEND.append((e.get('col',''),f'N. {n}',f'N. {w}',f'batch 2, p{e["p"]:03d}: N. sequence {a_}, [{n}], {b_}; glyph confirms printed digit'))
                    e['label']=e['label'].replace(f'N. {n}',f'‡N. {n}',1); e['nfix']=a_+1
                else:
                    NUM.log(e['p'],e.get('col',''),'N.',str(n),w,'rules (N. sequence)'+('+glyph' if g==w[di] else '')+('+tesseract' if tsn==w else ''),0.95 if (g==w[di] or tsn==w) else 0.8,e['label'][:40])
                    e['label']=e['label'].replace(f'N. {n}',f'N. {w}',1)
                ns[q]=a_+1
        if ns and all(n is not None for n in ns):
            med=sorted(ns)[len(ns)//2]; prev=None
            for q,n in enumerate(ns):          # far-off labels (misreads) keep their place
                if abs(n-med)>150: ns[q]=prev if prev is not None else n
                prev=ns[q]
        if all(n is not None for n in ns) and ns!=sorted(ns) and sorted(ns)==list(range(ns and min(ns) or 0,(ns and min(ns) or 0)+len(ns))) or \
           (all(n is not None for n in ns) and ns!=sorted(ns) and sum(a>b for a,b in zip(ns,ns[1:]))==1):
            k=sorted(range(len(blocks)),key=lambda q:ns[q]); blocks=[blocks[q] for q in k]
            NUM.log(it[i][1],'','order',' '.join(map(str,ns[:3]))+'…',' '.join(map(str,sorted(ns)[:3]))+'…','layout (reading order across spanning heading, sorted by N.)',0.9,'')
        out.append(it[i]); [out.extend(b) for b in blocks]; out.extend(cur); i=j
    return out
def fixN(it):
    ents=[x[1] for x in it if x[0]=='e' and nlab(x[1]) is not None]; N=None
    for k,e in enumerate(ents):
        n=nlab(e); star='*' in e['label'][:12]
        nxt=nlab(ents[k+1]) if k+1<len(ents) else None
        if N is None or n==N+1 or (star and n==N): N=n; continue
        want=N+1; td=re.findall(r'\d+',e['ts'][:12]); tsok=bool(td) and int(td[0])==want
        sub=len(str(n))==len(str(want)) and sum(a!=b for a,b in zip(str(n),str(want)))==1
        if (tsok or sub) and (nxt is None or nxt==want+1):
            NUM.log(e['p'],e.get('col',''),'N.',str(n),str(want),'rules (N. sequence)'+('+tesseract' if tsok else ''),0.95 if tsok else 0.85,e['label'][:40])
            e['label']=e['label'].replace(f'N. {n}',f'N. {want}',1); N=want
        else:
            NUM.log(e['p'],e.get('col',''),'N.',str(n),str(n),'kept (N. sequence break; possible misprint or gap)',0.5,e['label'][:40]); N=n
    return N
def resolve(e,p,col,stats,out):
    label=e['label'] or ''
    lab,refs=split_can(e['kr']); _,trefs=split_can(e['ts'].replace('Can.','can.').replace(' an.',' can.'))
    if refs is None and not label: refs=e['kr']
    if trefs is None:
        m=re.search(r'[-—–]\s*c?an\.?',e['ts']); trefs=e['ts'][m.end():] if m else e['ts']
    if refs is None: out.append(f'E {label}'); return
    g=glyph_for(p,e.get('boxes'))
    seq,dec=R.resolve_list(refs,trefs,g); how=''
    if seq is None:
        r2=re.sub(r'(?<=\d)S|S(?=\d)','5',refs); seq,dec=R.resolve_list(r2,trefs,lambda *a:None); how=' (after S→5)'
    if seq is None:
        seq,dec=R.resolve_list(trefs,trefs,lambda *a:None); how=' (tesseract reading only)'
        if seq is not None: NUM.log(p,col,'refs',refs.strip()[:80],R.fmt(seq)[:80],'tesseract fallback (kraken list unparseable)',0.6,label[:40])
    if seq is None:
        NUM.log(p,col,'refs',refs.strip(),refs.strip(),'unresolved (raw kept)',0.3,label[:40])
        out.append(f'E {label} | {refs.strip()}'); return
    for i,ocr,ch,meth,cf in dec:
        stats[meth]=stats.get(meth,0)+1
        NUM.log(p,col,f'ref {i+1}',ocr,ch,meth+how,cf,label[:40])
    out.append(f'E {label} | {R.fmt(seq)}')
POPES={35:('PIUS IV','1559-1565'),36:('S. PIUS V','1566-1572'),37:('GREGORIUS XIII','1572-1585'),38:('SIXTUS V','1585-1590'),
39:('GREGORIUS XIV','1590-1591'),40:('INNOCENTIUS IX','1591'),41:('CLEMENS VIII','1592-1605'),42:('PAULUS V','1605-1621'),43:('GREGORIUS XV','1621-1623'),
44:('URBANUS VIII','1623-1644'),45:('INNOCENTIUS X','1644-1655'),46:('ALEXANDER VII','1655-1667'),47:('CLEMENS IX','1667-1669'),48:('CLEMENS X','1670-1676'),
49:('INNOCENTIUS XI','1676-1689'),50:('ALEXANDER VIII','1689-1691'),51:('INNOCENTIUS XII','1691-1700'),52:('CLEMENS XI','1700-1721'),53:('INNOCENTIUS XIII','1721-1724'),
54:('BENEDICTUS XIII','1724-1730'),55:('CLEMENS XII','1730-1740'),56:('BENEDICTUS XIV','1740-1758'),57:('CLEMENS XIII','1758-1769'),58:('CLEMENS XIV','1769-1774'),
59:('PIUS VI','1775-1799'),60:('PIUS VII','1800-1823'),61:('LEO XII','1823-1829'),62:('PIUS VIII','1829-1830'),63:('GREGORIUS XVI','1831-1846'),
64:('PIUS IX','1846-1878'),65:('LEO XIII','1878-1903'),66:('PIUS X','1903-1914'),67:('BENEDICTUS XV','1914-1922')}
HFIX={'INDULGENTHS':'INDULGENTIIS'}
def fixheads(it):
    prev=None; out=[]
    for x in it:
        if x[0]=='h':
            t=x[1].rstrip('. '); p=x[2] if len(x)>2 else ''
            for a_,b_ in HFIX.items():
                if a_ in t: NUM.log(p,'','heading',a_,b_,'rules (heading word)',0.95,t[:40]); t=t.replace(a_,b_)
            if out and out[-1][0]=='h' and re.fullmatch(r'[A-Z][A-Z .,]+',t) and not re.match(r'[IVX]+ ',t) and re.match(r'\d+ – S\. C\.',out[-1][1]):
                out[-1][1]+=' '+t; continue
            m=re.match(r'^(\w{1,3})\s*[-—–]\s*(.+)$',t)
            if m:
                body=m[2]; num=m[1]
                pm=re.match(r'(.+?)\s*\(a\.\s*([\dSO]{4}(?:-[\dSO]{4})?)\)$',body)
                if pm:
                    name=pm[1]; n=int(num) if num.isdigit() else None
                    if prev is not None and n!=prev+1:
                        NUM.log(p,'','pope no.',num,str(prev+1),'rules (heading sequence)'+(' + cross-ref (papal chronology)' if POPES.get(prev+1,('',))[0]==name else ''),0.95,name)
                        n=prev+1
                    prev=n; yrs=pm[2]
                    if n in POPES and POPES[n][0]==name and yrs!=POPES[n][1]:
                        NUM.log(p,'','years',yrs,POPES[n][1],'cross-ref (papal chronology)',0.95,name); yrs=POPES[n][1]
                    t=f'{n} – {name} (a. {yrs})'
                else: t=f'{num} – {body}'
            x=['h',t]
        out.append(x)
    return out
def run(pages,col0,lastN):
    it=fixheads(reorder(collect(pages))); N=fixN(it); out=[]; col=col0-1; stats={}; p=None
    for k,x,*_ in it:
        if k=='p': p=x; out.append(f'@p {x}')
        elif k=='col': col=x; out.append(f'@col {x}')
        elif k=='h': out.append('H '+x)
        else: resolve(x,x['p'],col,stats,out)
    return out,N,stats
if __name__=='__main__':
    pages=list(map(int,sys.argv[1:])) or list(range(97,191))
    out,N,st=run(pages,141,93)
    (W/'src-b2').mkdir(exist_ok=True); (W/'src-b2/B.txt').write_text('\n'.join(out)+'\n')
    lf=W/'logs/b2-autoresolved.tsv'
    if lf.exists(): lf.write_text(''.join(l for l in open(lf) if not l.startswith('B\t')))
    NUM.save('B')
    ef=W/'logs/emendations-b2.tsv'
    old=[l for l in (ef.read_text().splitlines()[1:] if ef.exists() else []) if '\tbatch 2, p' in l and not re.search(r'p(0?9[7-9]|1[0-8]\d|190):',l)]
    ef.write_text('col\tprinted\tcorrected\tnote\n'+''.join(l+'\n' for l in old)+''.join('\t'.join(map(str,r))+'\n' for r in EMEND))
    print('emend',len(EMEND),'lastN',N,st,'lines',len(out))
