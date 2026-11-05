"""Glyph-shape check for old-style figures: 0 1 2 sit on the x-height band, 6 8 rise above it,
3 4 5 7 9 descend below the baseline. Own connected-component segmentation of each ALTO line
(Kraken's glyph boxes are too loose), mapped to Kraken's characters word by word."""
import xml.etree.ElementTree as ET, pathlib, statistics
from PIL import Image
import numpy as np
from scipy import ndimage
W=pathlib.Path(__file__).resolve().parent.parent
CLS={**{d:'x' for d in '012'},**{d:'a' for d in '68'},**{d:'d' for d in '34579'}}
XL=set('acemnorsuvwxz')
_alto={}; _img={}; _ref={}
def tag(e): return e.tag.split('}')[-1]
def lines(p):
    if p in _alto: return _alto[p]
    r=ET.parse(W/f'alto/p{p:03d}.xml').getroot(); L=[]
    for tl in r.iter():
        if tag(tl)!='TextLine': continue
        ws=[s.get('CONTENT') for s in tl.iter() if tag(s)=='String']
        box=[int(tl.get(k)) for k in('HPOS','VPOS','WIDTH','HEIGHT')]
        L.append(dict(box=box,txt=' '.join(ws)))
    _alto[p]=L; return L
def img(p):
    if p not in _img:
        if len(_img)>3: _img.clear()
        _img[p]=np.asarray(Image.open(W/f'img/p{p:03d}.jpeg').convert('L'))<150
    return _img[p]
_xh={}
def page_xh(p):
    """median ink height of glyphs Kraken read as 0/1/2 (x-height figures)."""
    if p in _xh: return _xh[p]
    I=img(p); H=[]
    for l in lines(p):
        bd=band0(p,l)
        if not bd: continue
        x0,y0,w,h=l['box']; ref=(bd[0],bd[1],0,None); _b=lambda: None
        sm=segmap0(p,l,bd)
        if not sm: continue
        for wd in sm:
            for c,bx in wd:
                if c in '012' and bx:
                    col=I[max(0,y0-int(h*.3)):y0+int(h*1.3),bx[0]:bx[1]].any(1); rows=np.where(col)[0]
                    if len(rows)<5: continue
                    runs=np.split(rows,np.where(np.diff(rows)>1)[0]+1); r=max(runs,key=len); H.append(len(r))
    _xh[p]=int(statistics.median(H)) if len(H)>20 else 23
    return _xh[p]
def band0(p,line):
    I=img(p); x0,y0,w,h=line['box']
    ya=max(0,y0-int(h*.3)); yb=min(I.shape[0],y0+int(h*1.3))
    prof=I[ya:yb,x0:x0+w].sum(1); m=prof.max()
    if m==0: return None
    c=int(np.argmax(prof)); t=c; bt=c
    while t>0 and prof[t-1]>.45*m: t-=1
    while bt<len(prof)-1 and prof[bt+1]>.45*m: bt+=1
    return t+ya,bt+ya
def band(p,line):
    """x-height band: the page-typical x-height window holding the most ink."""
    I=img(p); x0,y0,w,h=line['box']; xh=page_xh(p)
    ya=max(0,y0-int(h*.3)); yb=min(I.shape[0],y0+int(h*1.3))
    prof=I[ya:yb,x0:x0+w].sum(1).astype(float)
    if prof.max()==0 or len(prof)<=xh: return None
    cs=np.concatenate([[0],np.cumsum(prof)]); win=cs[xh+1:]-cs[:-xh-1]
    t=int(np.argmax(win)); return t+ya,t+xh+ya
def blobs(p,line,bd=None):
    I=img(p); x0,y0,w,h=line['box']; bd=bd or band(p,line)
    if not bd: return []
    t,bt=bd; xa=max(0,x0-5)
    sub=I[t:bt+1,xa:x0+w+15]; cols=sub.sum(0)>0
    M=[];i=0;n=len(cols)
    while i<n:
        if cols[i]:
            j=i
            while j<n and cols[j]: j+=1
            M.append([i+xa,j+xa]); i=j
        else: i+=1
    # merge slivers produced by thin hairlines
    out=[]
    for q in M:
        if out and q[0]-out[-1][1]<=1 and (q[1]-q[0]<4 or out[-1][1]-out[-1][0]<4): out[-1][1]=q[1]
        else: out.append(q)
    return [q+[t,bt] for q in out]
def segmap0(p,line,bd): return segmap(p,line,bd)
def segmap(p,line,bd=None):
    words=line['txt'].split(); B=blobs(p,line,bd)
    if not B or not words: return None
    gaps=sorted((B[i+1][0]-B[i][1] for i in range(len(B)-1)),reverse=True)
    if len(words)-1>len(gaps): return None
    thr=gaps[len(words)-2] if len(words)>1 else 1e9
    G=[[B[0]]]
    for i in range(1,len(B)):
        if B[i][0]-B[i-1][1]>=thr: G.append([])
        G[-1].append(B[i])
    if len(G)!=len(words): return None
    return [[(c,(bl[i] if len(bl)==len(wd) else None)) for i,c in enumerate(wd)] for wd,bl in zip(words,G)]
def line_refs(p,line):
    key=(p,tuple(line['box']))
    if key in _ref: return _ref[key]
    sm=segmap(p,line); bd=band(p,line); r=None
    if sm and bd: r=(bd[0],bd[1],max(8,bd[1]-bd[0]),sm)
    _ref[key]=r; return r
def cls_of(ref,b,p=None,strict=False):
    t,bt,xh,_=ref; I=img(p); x0,x1=b[0],b[1]
    dn=I[int(bt+.13*xh)+1:int(bt+.75*xh)+1,x0:x1].any(1).sum()
    up=I[int(t-.75*xh):int(t-.13*xh),x0:x1].any(1).sum()
    z=.12*xh
    if strict:
        if dn>=2*z and up<=1: return 'd'
        if up>=2*z and dn<=1: return 'a'
        if dn==0 and up==0: return 'x'
        return None
    if dn>z and dn>=up: return 'd'
    if up>z: return 'a'
    return 'x'
def find_line(p,bx):
    def ov(l):
        x0,y0,w,h=l['box']; return max(0,min(x0+w,bx[2])-max(x0,bx[0]))*max(0,min(y0+h,bx[3])-max(y0,bx[1]))
    return max(lines(p),key=ov)
def decide(p,boxes,token_digits,di,cands):
    """boxes: [x0,y0,x1,y1] of the entry's lines; token_digits: the token's digits as Kraken read them;
    di: index of the disputed digit; cands: candidate digits. Returns (digit, class) or None."""
    for bx in boxes:
        line=find_line(p,bx); ref=line_refs(p,line)
        if not ref: continue
        flat=[(c,b) for wd in ref[3] for c,b in wd if c.isdigit()]
        ds=''.join(c for c,_ in flat); k=ds.find(token_digits)
        if k<0: continue
        b=flat[k+di][1]
        if b is None: return None
        cl=cls_of(ref,b,p,strict=True)
        if cl is None: return None
        fit=[c for c in cands if CLS.get(c)==cl]
        return (fit[0],cl) if len(fit)==1 else None
    return None
if __name__=='__main__':
    import sys, collections
    cm=collections.Counter(); nl=ok_l=0
    for p in map(int,sys.argv[1:]):
        for line in lines(p):
            nl+=1; ref=line_refs(p,line)
            if not ref: continue
            ok_l+=1
            for wd in ref[3]:
                for c,b in wd:
                    if c.isdigit() and b: cm[(CLS[c],cls_of(ref,b,p))]+=1
    tot=sum(cm.values()); ok=sum(v for (a,b),v in cm.items() if a==b)
    print('lines',nl,'mapped',ok_l,'digits',tot,'agree',round(ok/tot,4),dict(cm))
