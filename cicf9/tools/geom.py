# page geometry: background-normalized image, header rule y, column rule x, body box
import numpy as np, json, sys
from PIL import Image
from scipy.ndimage import uniform_filter
def norm(n):
    a=np.asarray(Image.open(f'img/p{n:03d}.jpeg').convert('L')).astype(np.float32)
    bg=uniform_filter(a,101); return np.clip(a/np.maximum(bg,1)*255,0,255).astype(np.uint8)
def geom(n,a=None):
    if a is None: a=norm(n)
    H,W=a.shape; ink=(a<150)
    # header rule: long horizontal dark run in top 15%
    rows=ink[:int(H*.2)].sum(1); hy=int(np.argmax(rows)) if rows.max()>W*.4 else None
    # vertical rule: column in 40-60% with long dark run in body
    y0=(hy or int(H*.1))+150; y1=int(H*.9)
    cols=ink[y0:y1,int(W*.4):int(W*.6)].sum(0)
    vx=int(np.argmax(cols))+int(W*.4); vfrac=cols.max()/(y1-y0)
    # text extent
    xs=np.where(ink[y0:y1].sum(0)>5)[0]
    return dict(H=H,W=W,header_y=hy,rule_x=vx if vfrac>0.25 else None,rule_frac=round(float(vfrac),2),xl=int(xs.min()),xr=int(xs.max()))
if __name__=='__main__':
    for n in map(int,sys.argv[1:]): print(n,geom(n))
