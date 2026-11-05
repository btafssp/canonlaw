"""Batch 2 number resolution helpers + the auto-resolve log (logs/b2-autoresolved.tsv)."""
import re, pathlib, json
W=pathlib.Path(__file__).resolve().parent.parent
NUMFIX=str.maketrans({'I':'1','l':'1','|':'1','i':'1','o':'0','O':'0','ó':'6','s':'5','S':'5','B':'8','Z':'2','z':'2','g':'9','q':'9'})
# old-style figures: the usual Kraken/Tesseract confusions
CONF={'0':'96803','9':'0475','1':'74','3':'85','5':'368','6':'508','8':'360','4':'91','7':'1','2':'7'}
LOG=[]; SPOT=[]
def log(p,col,field,ocr,chosen,method,conf,ctx=''):
    LOG.append((p,col,field,ocr,chosen,method,f'{conf:.2f}',ctx))
    if conf<0.75: SPOT.append((p,col,field,ocr,chosen,method,f'{conf:.2f}',ctx))
def save(tag):
    f=W/'logs/b2-autoresolved.tsv'; new=not f.exists()
    with open(f,'a') as o:
        if new: o.write('part\tpage\tcol\tfield\tocr\tchosen\tmethod\tconfidence\tcontext\n')
        for r in LOG: o.write(tag+'\t'+'\t'.join(map(str,r))+'\n')
    LOG.clear()
def subs(s):
    """single-digit confusion substitutions of digit string s"""
    out=[]
    for i,ch in enumerate(s):
        for c in CONF.get(ch,''):
            t=s[:i]+c+s[i+1:]
            if t[0]!='0': out.append(t)
    return out
def subs2(s):
    o=set(subs(s))
    for t in list(o): o|=set(subs(t))
    o.discard(s); return o
def fix_seq(vals, lo, hi, strict=True, tess=None, glyph=None, where=None, slack=0, wheres=None):
    """vals: list of digit strings (OCR); returns list of ints that is ascending within [lo,hi].
    tess: optional parallel list from second reader; glyph(i,cands)->best or None.
    where=(p,col,field) for logging."""
    n=len(vals); res=[None]*n
    def ok(v,prev,nxt):
        return lo<=v<=hi and (prev is None or (v>prev if strict else v>=prev-slack)) and (nxt is None or (v<nxt if strict else v<=nxt+slack))
    ints=[int(v) if v.isdigit() else None for v in vals]
    for i in range(n):
        prev=res[i-1] if i else None
        if wheres: where=wheres[i]
        nxt=next((ints[j] for j in range(i+1,min(n,i+4)) if ints[j] is not None and lo<=ints[j]<=hi and (prev is None or ints[j]>=prev)),None)
        # the next value only bounds us when it agrees with the one after it (else it may itself be the misread)
        if nxt is not None:
            j=[k for k in range(i+1,n) if ints[k]==nxt][0]
            nn=next((ints[k] for k in range(j+1,min(n,j+3)) if ints[k] is not None),None)
            if nn is not None and nn<nxt-slack: nxt=None
        v=ints[i]; t=tess[i] if tess and i<len(tess) else None
        if v is not None and ok(v,prev,nxt):
            res[i]=v
            if t and t.isdigit() and int(t)!=v and where:
                tv=int(t)
                if ok(tv,prev,nxt):   # both pass: glyph decides, else Kraken (primary) kept
                    g=glyph(i,[vals[i],t]) if glyph else None
                    if g and g!=vals[i]: res[i]=int(g); log(*where,f'K {vals[i]} / T {t}',g,'glyph',0.8)
                    elif g: log(*where,f'K {vals[i]} / T {t}',vals[i],'glyph',0.8)
                    else: log(*where,f'K {vals[i]} / T {t}',vals[i],'kraken (both pass rules)',0.6)
            continue
        # rule failure: second reader, then confusion substitutions
        if t and t.isdigit() and ok(int(t),prev,nxt):
            res[i]=int(t)
            if where: log(*where,vals[i],t,'rules+tesseract',0.9)
            continue
        cands=[int(c) for c in (subs(vals[i]) if v is not None else []) if ok(int(c),prev,nxt)]
        if not cands and v is not None: cands=[int(c) for c in subs2(vals[i]) if ok(int(c),prev,nxt)]
        if len(cands)==1:
            res[i]=cands[0]
            if where: log(*where,vals[i],str(cands[0]),'rules (order/range)',0.85)
        elif cands:
            g=glyph(i,[str(c) for c in cands]) if glyph else None
            if g: res[i]=int(g); 
            else:
                # closest to the neighbours' midpoint
                mid=((prev or lo)+(nxt or (prev or lo)+2))/2; res[i]=min(cands,key=lambda c:abs(c-mid))
            if where: log(*where,vals[i],str(res[i]),'rules+glyph' if g else 'rules (nearest of %d)'%len(cands),0.75 if g else 0.5)
        else:
            res[i]=v
            if where: log(*where,vals[i],str(v),'misprint? kept as printed (no candidate fits)',0.4)
    return res
