"""Auto-resolution of canon reference lists ('1435 § 1; 1556; ...') from Kraken + Tesseract.
Per item: candidates from both readers (with the '§' that Kraken reads as 5/8/9/6/S recovered) and
single-digit old-style confusions; a Viterbi pass picks the ascending sequence with the best score.
Score: Kraken parse +2, Tesseract parse +2, plain-'§' parse +1, cited in batch 1/C (cross-ref) +1,
excluded by Tabella A-I (canon/§ without fontes) -6, confusion substitution -2.5 (or glyph-confirmed +1)."""
import re, json, pathlib, math, collections
W=pathlib.Path(__file__).resolve().parent.parent
NUMFIX=str.maketrans({'I':'1','l':'1','|':'1','i':'1','o':'0','O':'0','ó':'6','$':'§','S':'§','s':'§',')':'§','(':'§','}':'§','/':'§'})
CONF={'0':'96','9':'04','1':'74','3':'85','5':'36','6':'50','8':'36','4':'91','7':'1','2':'7'}
MARK='§5896'
# ---- cross-reference sets ----
def _load_cited():
    c=collections.Counter()
    for f in (W/'export').glob('tabella-*.tsv'):
        for ln in f.read_text().split('\n')[1:]:
            parts=ln.split('\t')
            if len(parts)<5: continue
            for it in parts[4].split(';'):
                m=re.match(r'\s*(\d+)(?:\s*§\s*([\d, ]+))?',it)
                if m:
                    c[int(m[1])]+=1
                    for s in re.findall(r'\d+',m[2] or ''): c[(int(m[1]),int(s))]+=1
    return c
CITED=_load_cited()
NOFONT=set()   # (can,None) whole canon; (can,s) paragraph
def load_A1(lines):
    for l in lines:
        m=re.match(r'^(\d+)(?:\s*§\s*([\d, ]+))?$',l.strip())
        if not m: continue
        if m[2]:
            for s in re.findall(r'\d+',m[2]): NOFONT.add((int(m[1]),int(s)))
        else: NOFONT.add((int(m[1]),None))
def _a1_from_pilot():
    for p in (27,28,29,30):
        f=W/f'src/p{p:03d}.txt'
        if f.exists(): load_A1(f.read_text().split('\n'))
_a1_from_pilot()
def excluded(c,ss):
    if (c,None) in NOFONT: return True
    return any((c,s) in NOFONT for s in ss)
# ---- candidate generation ----
def item_cands(tok):
    """'143551' -> [(1435,(1,)), (14355,..)...] list of (can, ss, how)"""
    t0=tok.translate(NUMFIX).strip(' .,;:-»()')
    t0=re.sub(r'(?<=[\d§])\s*\.\s*(?=\d)',', ',t0).replace('-','')
    f=t0.replace(' ','').strip('.,;:-»()')
    f=re.sub(r'(?<=[§5896]),','',f) if re.match(r'\d{1,4}[§5896],\d',f) else f
    f=re.sub(r'§+','§',f)
    out=[]
    if not f: return out
    m=re.fullmatch(r'(\d{1,4})§([\d,]+)',f)
    if m and re.fullmatch(r'\d(,\d)*,?',m[2]): out.append((int(m[1]),tuple(int(x) for x in m[2].strip(',').split(',')),'sect'))
    if re.fullmatch(r'\d{1,4}',f): out.append((int(f),(),'plain'))
    for i in range(1,5):
        can,rest=f[:i],f[i:]
        if not can.isdigit() or not rest or rest[0] not in MARK: continue
        r=rest[1:].strip(',')
        if re.fullmatch(r'\d(,\d)*',r):
            out.append((int(can),tuple(int(x) for x in r.split(',')),'glued'))
    m=re.fullmatch(r'(\d{1,4}),?((?:\d,)*\d)',f)   # marker dropped: '1255 1, 2' -> '12551,2'
    if m and ',' in f: out.append((int(m[1]),tuple(int(x) for x in m[2].split(',')),'nomark'))
    m=re.fullmatch(r'(\d{1,4})\s+(\d(?:,\s?\d)*)',t0)         # marker dropped, space kept: '1398 1'
    if m: out.append((int(m[1]),tuple(int(x) for x in re.split(r',\s?',m[2])),'nomark'))
    if re.fullmatch(r'\d{5}',f): out.append((int(f[:4]),(int(f[4]),),'nomark'))
    seen=set(); res=[]
    for c in out:
        k=c[:2]
        if k in seen or not 1<=c[0]<=2414 or list(c[1])!=sorted(set(c[1])) or any(not 1<=s<=9 for s in c[1]): continue
        seen.add(k); res.append(c)
    return res
def split_items(s):
    s=(s or '').replace(':',';')
    s=re.sub(r'((?:,|§|\$|S)\s?\d)5\s(?=\d{3})',r'\1; ',s)   # '§ 1, 25 1341' : ';' read as '5'
    parts=[p for p in re.split(r';',s) if p.strip(' .,-')]
    # Kraken sometimes reads ';' as ',': split '..., 1013 § 2, 1110' where a ',' precedes a 3-4 digit number
    out=[]
    for p in parts:
        out.extend(x for x in re.split(r',\s*(?=\d{3,4}(?:[§5S89]\s?\d|\b)|\d{5}\b)|(?<=\d)\s+(?=\d{3,4}(?:[§5S89]\s?\d|\b)|\d{5}\b)',p) if x.strip(' .,-'))
    return out
def subs(n):
    s=str(n); o=[]
    for i,ch in enumerate(s):
        for c in CONF.get(ch,''):
            t=s[:i]+c+s[i+1:]
            if t[0]!='0' and 1<=int(t)<=2414: o.append(int(t))
    return o
def resolve_list(kr, ts, glyph=None):
    """returns (items, decisions) ; items=[(can,ss)], decisions=[(idx,ocr,chosen,method,conf)]"""
    K=split_items(kr); T=split_items(ts) if ts else []
    Kc=[item_cands(x) for x in K]; Tc=[item_cands(x) for x in T]
    # align T to K by position if counts equal, else by best canon-string match within a window
    tmap={}
    if len(T)==len(K): tmap={i:i for i in range(len(K))}
    elif T:
        j=0
        for i in range(len(K)):
            ks={str(c[0]) for c in Kc[i]}
            best=None
            for jj in range(j,min(len(T),j+3)):
                ts_={str(c[0]) for c in Tc[jj]}
                sc=max((_sim(a,b) for a in ks for b in ts_),default=0)
                if sc>=0.6 and (best is None or sc>best[0]): best=(sc,jj)
            if best: tmap[i]=best[1]; j=best[1]+1
    pos=[]
    for i in range(len(K)):
        cand={}
        def add(k,sc,how):
            if k not in cand or cand[k][0]<sc: cand[k]=(sc,how)
        for c in Kc[i]: add(c[:2],2+(1 if c[2]=='sect' else .6 if c[2]=='plain' else .5 if c[2]=='glued' else 0),'kraken')
        tc=Tc[tmap[i]] if i in tmap else []
        for c in tc:
            k=c[:2]; prev=cand.get(k,(0,''))[0]
            cand[k]=(prev+2+(0.5 if c[2] in('sect','plain') else 0),'agree' if prev else 'tesseract')
        for k in list(cand):
            for n in subs(k[0]):
                if (n,k[1]) not in cand: cand[(n,k[1])]=(cand[k][0]-2.5,'conf')
        for k in list(cand):
            sc,how=cand[k]
            if excluded(*k): sc-=6
            if CITED.get(k[0]): sc+=min(1,math.log1p(CITED[k[0]])/3)
            cand[k]=(sc,how)
        cand[('RAW',i)]=(-4,'raw')      # escape hatch: item kept unresolved, no order constraint
        pos.append(cand)
    seq=_viterbi(pos)
    if seq is None: return None,[]
    dec=[]
    for i,k in enumerate(seq):
        cand=pos[i]; sc,how=cand[k]
        if k[0]=='RAW':
            kt=max(Kc[i],key=lambda c:RANK[c[2]])[:2] if Kc[i] else None
            tt=Tc[tmap[i]][0][:2] if i in tmap and Tc[tmap[i]] else None
            dec.append((i,K[i].strip()+(' / T '+T[tmap[i]].strip() if i in tmap else ''),fmt([kt or tt or (K[i].strip(),())]),'unresolved item (best single reading kept; out of order or unparseable)',0.3))
            continue
        kr_top=max(Kc[i],key=lambda c:RANK[c[2]])[:2] if Kc[i] else None
        t_top=Tc[tmap[i]][0][:2] if i in tmap and Tc[tmap[i]] else None
        if kr_top==k and t_top in (k,None): continue          # readers agree, or Tesseract silent
        alts=sorted([(v[0],kk) for kk,v in cand.items() if kk!=k and kk[0]!='RAW'],reverse=True)
        margin=sc-(alts[0][0] if alts else -9)
        if kr_top==k:
            if not _fits(seq,i,t_top): method='rules+kraken (tesseract misread)'
            elif excluded(*t_top) or CITED.get(k[0],0)>CITED.get(t_top[0],0): method='cross-ref'
            else: method='kraken (both pass rules)'
        elif t_top==k: method='rules+tesseract'
        else: method='rules (order/range)'
        conf=0.95 if margin>=3 else 0.85 if margin>=1.5 else 0.7 if margin>=0.75 else 0.5
        if method=='rules+kraken (tesseract misread)': conf=max(conf,0.85)
        # glyph shape: test the one digit where the competing readings differ
        if glyph and kr_top:
            rival=[x for x in (kr_top,t_top) if x and x!=k] or ([alts[0][1]] if alts else [])
            for r in rival[:1]:
                a_,b_=str(k[0]),str(r[0])
                if len(a_)!=len(b_) or sum(x!=y for x,y in zip(a_,b_))!=1: continue
                di=[j for j,(x,y) in enumerate(zip(a_,b_)) if x!=y][0]
                g=glyph(i,re.sub(r'\D','',K[i].translate(NUMFIX)),di,(a_[di],b_[di]))
                if g is None: continue
                if g==a_[di]:
                    conf=max(conf,0.9); method=method+'+glyph' if method!='kraken (both pass rules)' else 'glyph'
                elif _fits(seq,i,r) and not excluded(*r):
                    seq[i]=k=r; method='glyph'; conf=0.85
                else:
                    method+=' (glyph disagrees; kept by order rule)'; conf=min(conf,0.6)
        if method=='kraken (both pass rules)': conf=min(conf,0.6)
        dec.append((i,K[i].strip()+(' / T '+T[tmap[i]].strip() if i in tmap else ''),fmt([k]),method,conf))
    seq=[ (lambda d: d)(x) for x in seq]
    for i,x in enumerate(seq):
        if x[0]=='RAW':
            kt=max(Kc[i],key=lambda c:RANK[c[2]])[:2] if Kc[i] else None
            tt=Tc[tmap[i]][0][:2] if i in tmap and Tc[tmap[i]] else None
            seq[i]=kt or tt or (K[i].strip(),())
    return seq,dec
RANK={'sect':3,'plain':2.6,'glued':2.5,'nomark':1}
def _viterbi(pos):
    """best-scoring strictly ascending path; ('RAW',i) states pass the previous value through"""
    best=[]
    for i,cand in enumerate(pos):
        cur={}
        for k,(sc,_) in cand.items():
            if i==0: cur[k]=(sc,None,-1 if k[0]=='RAW' else k[0]); continue
            if k[0]=='RAW': pr=[(v[0],pk,v[2]) for pk,v in best[-1].items()]
            else: pr=[(v[0],pk,k[0]) for pk,v in best[-1].items() if v[2]<k[0]]
            if pr: v,pk,e=max(pr,key=lambda x:x[0]); cur[k]=(v+sc,pk,e)
        if not cur: return None
        best.append(cur)
    if not best: return None
    k=max(best[-1],key=lambda x:best[-1][x][0]); seq=[k]
    for i in range(len(best)-1,0,-1): k=best[i][k][1]; seq.append(k)
    return seq[::-1]
def _fits(seq,i,k):
    if k is None: return False
    L=[x for x in seq[:i] if x[0]!='RAW']; Rr=[x for x in seq[i+1:] if x[0]!='RAW']
    return (not L or L[-1][0]<k[0]) and (not Rr or k[0]<Rr[0][0])
def _sim(a,b):
    import difflib; return difflib.SequenceMatcher(None,a,b).ratio()
def fmt(lst): return '; '.join(f'{c}'+(f' § {", ".join(map(str,ss))}' if ss else '') for c,ss in lst)
