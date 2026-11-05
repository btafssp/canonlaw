# Second reader: Tesseract on background-normalized, 1.5x upscaled page halves.
# Split x = least-covered x (by Kraken line boxes) in the middle of the page.
import sys, json, subprocess, numpy as np
sys.path.insert(0,'tools'); from geom import norm
from rule import rule_x
from PIL import Image
T='/opt/homebrew/bin/tesseract'
WL='0123456789§,;.-»()Can '
def split_x(n,W):
    L=json.load(open(f'lines/p{n:03d}.json'))
    cov=np.zeros(W)
    for l in L:
        if l['x1']-l['x0']<0.45*W: cov[l['x0']:l['x1']]+=1
    a,b=int(W*.38),int(W*.62); return a+int(np.argmin(cov[a:b])), L
def run(n,mode):
    a=norm(n); H,W=a.shape
    r=rule_x(a); sx=r[1] if r[0]>800 else W
    out={}
    for side,(x0,x1) in (('L',(0,sx)),('R',(sx,W))):
        if x1-x0<50: out[side]=[]; continue
        im=Image.fromarray(a[:,x0:x1]); im=im.resize((im.width*3//2,im.height*3//2),Image.LANCZOS)
        fn=f'tmp/t{n:03d}{side}.png'; im.save(fn)
        args=[T,fn,'-','--psm','6']+(['-c','tessedit_char_whitelist='+WL] if mode=='num' else [])+['tsv']
        tsv=subprocess.run(args,capture_output=True,text=True).stdout
        words=[]
        for r in tsv.splitlines()[1:]:
            f=r.split('\t')
            if len(f)==12 and f[11].strip():
                x,y,w,h=(int(v)*2//3 for v in f[6:10]); words.append(dict(x0=x+x0,y0=y,x1=x+x0+w,y1=y+h,text=f[11],conf=float(f[10]),line=(int(f[2]),int(f[3]),int(f[4]))))
        out[side]=words
    out['split_x']=sx
    json.dump(out,open(f'tess/p{n:03d}.json','w'),ensure_ascii=False)
    for side in 'LR':
        cur=None; s=[]
        for w in out[side]:
            if w['line']!=cur: s.append('\n'); cur=w['line']
            s.append(w['text']+' ')
        open(f'tess/p{n:03d}{side}.txt','w').write(''.join(s).strip()+'\n')
if __name__=='__main__':
    mode=sys.argv[1]
    for n in map(int,sys.argv[2:]): run(n,mode); print(n,'ok')
