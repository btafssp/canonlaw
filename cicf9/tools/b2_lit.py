"""Tab. B part V (Fontes ex libris liturgicis, cols 313-328): rebuild entries from the OCR lines in src-b2/B.txt.
Entries are 'label — can. refs' spread over several lines; refs are canons (ascending) with § paragraphs.
Rewrites the section in place as 'E label | refs'; logs to logs/b2-autoresolved.tsv (part L)."""
import re, sys, pathlib
W=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(W/'tools')); import b2_num as NUM
f=W/'src-b2/B.txt'; L=f.read_text().split('\n')
st=next(i for i,l in enumerate(L) if l.startswith('H V – FONTES EX LIBRIS LITURGICIS'))
head=L[:st]
import json, b2_refs as R
from b1_parse import tess_text_for
def page_lines(p):
    J=json.load(open(W/f'lines/p{p:03d}.json')); TW=(lambda d:d['L']+d.get('R',[]))(json.load(open(W/f'tess/p{p:03d}.json')))
    nums=sorted([l for l in J if l['y0']<560 and re.fullmatch(r'\d{3}',l['text'].strip())],key=lambda l:l['x0'])
    mid=(nums[0]['x0']+nums[-1]['x1'])/2; c0=int(nums[0]['text'])
    body=[l for l in J if l['y0']>=520 and not (l['y0']>=3470 and re.fullmatch(r'\d{3}|.*Vol\. ?IX\.?',l['text'].strip())) and l not in nums and not re.fullmatch(r'C\. ?[1I]\. ?C\..*|Tabella B',l['text'].strip())]
    span=[l for l in body if l['x0']<mid-200 and l['x1']>mid+200]
    left=sorted([l for l in body if l not in span and (l['x0']+l['x1'])/2<mid],key=lambda l:l['y0'])
    right=sorted([l for l in body if l not in span and (l['x0']+l['x1'])/2>=mid],key=lambda l:l['y0'])
    out=[f'@p {p}',f'@col {c0}']+['H '+l['text']+'\x00'+tess_text_for(TW,l) for l in span+left]+[f'@col {c0+1}']+['H '+l['text']+'\x00'+tess_text_for(TW,l) for l in right]
    return out
sec=[]
for p in range(183,191): sec+=page_lines(p)
sec=sec[next(i for i,l in enumerate(sec) if 'FONTES EX LIBRIS' in l):]
sec=['@p 183','@col 313']+sec
SEP=re.compile(r'(?:\s*[—–¬-]+\s*|\s+|^)can(?:\.|¬|\s)\s*')
HEAD=re.compile(r'^(\d|[IVX]+) – [A-Z][A-Z ]+[A-Z]I?\.?$')
SG='§5896S)$'
BOOK=[0]
def fixlab(t):
    if BOOK[0]==4: t=re.sub(r'\b[cC]\. [I1]\b','c. 1',t)
    else: t=re.sub(r'\b[cC]\. 1\b','c. I',t)
    t=re.sub(r'^[Il1]\. ([IV])',r'l. \1',t); t=re.sub(r'\bIl\b','II',t); t=re.sub(r'\bC\. ([IVX])',r'c. \1',t)
    t=re.sub(r'\b(c\. [IVX]+)\. n\.',r'\1, n.',t); t=re.sub(r'\s+',' ',t).strip(' ,')
    return t
def items(raw):
    raw=re.sub(r'(\d)\.(?=\s|;|$)',r'\1',raw.rstrip('. '))
    raw=raw.replace('§I','§ 1').replace('SI','§ 1').replace('S I','§ 1')
    raw=re.sub(r'(\d)\s*[)S\$/?]\s*(?=\d)',r'\1 § ',raw)
    raw=re.sub(r'(§\s?\d)(\d{3,4})\b',r'\1; \2',raw)
    raw=raw.replace('ï','i'); raw=re.sub(r'(\d)s\b',r'\g<1>5',raw)
    out=[]
    for it in re.split(r'\s*[;]\s*|,\s+(?=\d{3,})',raw.strip(' ;,.')):
        it=it.strip()
        if it: out.append(it)
    return out
def parse_item(it,prev):
    """-> (canon, paras|None, how, conf)"""
    m=re.fullmatch(r'(\d{1,4})\s*§\s*([\d ,I]+)',it)
    if m: return int(m[1]),[x for x in re.split(r'[ ,]+',m[2].replace('I','1')) if x],'kraken',0.95
    toks=re.findall(r'\d+',it)
    if not toks or re.search(r'[A-Za-z]{2,}',it): return None
    if len(toks)==1 and int(toks[0])<=2414 and int(toks[0])>prev: return int(toks[0]),None,'kraken',0.95
    if len(toks)>=2 and len(toks[0])>=3 and all(len(x)==1 for x in toks[1:]) and toks[1:]==sorted(toks[1:]) and prev<int(toks[0])<=2414 and not re.search(r'\d\s+[5896]\s+\d',it):
        return int(toks[0]),toks[1:],'rules (§ sign lost in OCR; lone paragraph digit)',0.6
    cands=[]
    s=toks[0]; rest=toks[1:]
    # first token may be canon+§glyph(+para) glued
    for k in range(1,min(4,len(s))+1):
        c=int(s[:k]); tail=s[k:]
        if not (prev<c<=2414): continue
        if tail=='' and rest and len(rest[0])==1 and rest[0] in '5896' and len(rest)>1: cands.append((c,rest[1:]))
        elif tail=='' and rest and len(rest[0])==2 and rest[0][0] in '5896': cands.append((c,[rest[0][1]]+rest[1:]))
        elif tail and tail[0] in '5896' and len(tail)<=2: cands.append((c,([tail[1]] if len(tail)==2 else [])+rest))
        elif tail=='' and not rest: cands.append((c,None))
    cands=[(c,p) for c,p in cands if p is None or (p and all(x.isdigit() and 1<=int(x)<=9 for x in p) and p==sorted(p,key=int))]
    if not cands: return None
    c,p=max(cands,key=lambda x:x[0])          # longest canon reading that keeps order
    return c,p,('rules (canon order; § read as digit)' if len(cands)==1 else 'rules (canon order; longest canon of %d readings)'%len(cands)),(0.85 if len(cands)==1 else 0.6)
def refs(raw,ctx,p,col):
    out=[]; prev=0
    for it in items(raw):
        r=parse_item(it,prev)
        if not r:
            NUM.log(p,col,'can.',it,it,'unresolved item (kept as printed by OCR)',0.3,ctx[:40]); out.append(it); continue
        c,par,how,cf=r
        s=str(c)+(' § '+', '.join(par) if par else '')
        if how!='kraken' or s.replace(' ','')!=it.replace(' ',''):
            if how=='kraken': how='rules (§ normalised)'; cf=0.9
            NUM.log(p,col,'can.',it,s,how,cf,ctx[:40])
        out.append(s); prev=c
    # sequence gap: a-1, x, a+1 with x out of order -> a
    for i in range(1,len(out)-1):
        try: a,x,b=int(out[i-1].split()[0]),out[i],int(out[i+1].split()[0])
        except ValueError: continue
        if x.isdigit() and b==a+2 and int(x)!=a+1 and not (a<int(x)<b):
            NUM.log(p,col,'can.',x,str(a+1),'rules (canon sequence %d…%d)'%(a,b),0.7,ctx[:40]); out[i]=str(a+1)
    return '; '.join(out)
def quiet(raw):
    out=[]; prev=0
    for it in items(raw):
        r=parse_item(it,prev)
        if not r: out.append(None); continue
        out.append(r[:2]); prev=r[0]
    return out
VISUAL={('tit. De coemeterii benedictione','reos'):'1205 § 1', ('tit. De ordinatione presbyteri','990'):'999'}
def refs2(kr,ts,ctx,p,col):
    for (lab,bad),good in VISUAL.items():
        if fixlab(ctx)==lab and bad in kr:
            kr=kr.replace(bad,good,1); NUM.log(p,col,'can.',bad,good,'glyph (image inspected; OCR garbled)',0.9,ctx[:40])
    s=refs(kr,ctx,p,col)
    if not ts.strip(): return s
    K=[x.strip() for x in s.split(';')]; T=quiet(ts)
    if len(T)!=len(K): return s
    for i,(k,t) in enumerate(zip(K,T)):
        if not t: continue
        tv=str(t[0])+(' § '+', '.join(t[1]) if t[1] else '')
        if tv==k: continue
        kc=k.split()[0]; tc=str(t[0])
        if kc==tc: continue                     # differ only in § part: Kraken (box reader) kept
        if len(kc)==len(tc) and sum(x!=y for x,y in zip(kc,tc))==1:
            lo=int(K[i-1].split()[0]) if i and K[i-1].split()[0].isdigit() else 0
            hi=int(K[i+1].split()[0]) if i+1<len(K) and K[i+1].split()[0].isdigit() else 9999
            if not kc.isdigit(): continue
            kf=lo<int(kc)<hi; tf=lo<int(tc)<hi
            if kf and not tf: NUM.log(p,col,f'ref {i+1}',k+' / T '+tv,k,'rules+kraken (tesseract misread)',0.85,ctx[:40])
            elif tf and not kf: K[i]=tc+k[len(kc):]; NUM.log(p,col,f'ref {i+1}',k+' / T '+tv,K[i],'rules+tesseract',0.85,ctx[:40])
            elif R.CITED.get(int(kc),0)>0 and R.CITED.get(int(tc),0)==0: NUM.log(p,col,f'ref {i+1}',k+' / T '+tv,k,'cross-ref (kraken reading cited elsewhere in vol. 9)',0.85,ctx[:40])
            elif R.CITED.get(int(tc),0)>0 and R.CITED.get(int(kc),0)==0: K[i]=tc+k[len(kc):]; NUM.log(p,col,f'ref {i+1}',k+' / T '+tv,K[i],'cross-ref (tesseract reading cited elsewhere in vol. 9)',0.85,ctx[:40])
            else: NUM.log(p,col,f'ref {i+1}',k+' / T '+tv,k,'kraken (readers differ; both pass order rule)',0.6,ctx[:40])
    return '; '.join(K)
af=W/'logs/b2-autoresolved.tsv'
af.write_text(''.join(l for l in af.read_text().splitlines(True) if not l.startswith('L\t')))
fnn=[0]; res=[]; buf=''; ent=None; fn=None; p=col=0
def flush_ent():
    global ent
    if ent: res.append(f'E {fixlab(ent[0])} | {refs2(ent[1],ent[2],ent[0],p,col)}'); ent=None
for l in sec:
    if l.startswith('@p'): p=int(l[3:]); res.append(l); continue
    if l.startswith('@col'):
        if fn is not None: res.append(f'FN {fnn[0]} '+re.sub(r'\s+',' ',fn).strip().rstrip('.')+'.'); fn=None
        col=int(l[5:]); res.append(l); continue
    if l.startswith('FN '): res.append(l); continue
    tag,_,t=l.partition(' '); t,_,ts=t.partition('\x00')
    if tag=='E': lab,_,r=t.partition(' | '); t=lab+' — can. '+r
    t=t.strip().replace('ï','i')
    if re.fullmatch(r'[—–-]+',t): continue
    t=re.sub(r'^1\s*[—–-]\s*MISSALE','1 – MISSALE',t); t=re.sub(r'^([1-4IV]+)\s*[—–-]\s*([A-Z]{4})',r'\1 – \2',t)
    if fn is not None: fn+=(' ' if not fn.endswith('¬') else '')+t; fn=fn.replace('¬ ','').replace('¬',''); continue
    if re.match(r'^1 (Cum de fontibus|Omissis cuiusque)',t): flush_ent(); fn=t[2:]; fnn[0]+=1; continue
    if HEAD.match(t) or 'FONTES EX LIBRIS' in t:
        flush_ent()
        t=re.sub(r'ROMANUMI$','ROMANUM^2',t)
        if 'FONTES EX LIBRIS' in t: t='V – FONTES EX LIBRIS LITURGICIS^1'
        mb=re.match(r'^(\d) –',t)
        if mb: BOOK[0]=int(mb[1])
        res.append('H '+t.rstrip('.')); continue
    m=SEP.search(t)
    if ent and (not m) and not t.startswith(('tit','Rubrica','(App','l. ','I. ','Ordo')) and len(re.findall(r'[\d§;,I]',t))>=0.6*len(t.replace(' ','')):  # ref continuation line
        ent[1]+=' '+t; ent[2]+=' '+ts; continue
    if m and not buf and ent is None and not re.search(r'[a-z]',t[:m.start()]):
        pass
    if m:
        flush_ent()
        lab=((buf[:-1].rstrip() if m.start()>0 else buf.rstrip('¬ ')) if buf.endswith('¬') else (buf+' ' if buf else ''))+t[:m.start()]
        mt=re.search(r'[Cc]?an[.,]?\s',ts); ent=[lab,t[m.end():],ts[mt.end():] if mt else '']; buf=''
    else:
        flush_ent()
        buf=(buf[:-1] if buf.endswith('¬') else (buf+' ' if buf else ''))+t
flush_ent()
if fn is not None: res.append(f'FN {fnn[0]} '+fn)
if buf: res.append('E '+fixlab(buf)+' | ')
f.write_text('\n'.join(head+res))
NUM.save('L'); print('entries',sum(1 for r in res if r.startswith('E ')))
