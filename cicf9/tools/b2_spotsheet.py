"""Contact sheets of spot-check items: entry block crop, red box on the OCR token."""
import csv,sys,re,xml.etree.ElementTree as ET
from PIL import Image,ImageDraw,ImageFont
src=sys.argv[1] if len(sys.argv)>1 else 'logs/spotcheck-b2.tsv'
rows=list(csv.DictReader(open(src),delimiter='\t'))
F=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',22)
def tag(e): return e.tag.split('}')[-1]
_c={}
def lines(p):
    if p not in _c:
        L=[]
        for tl in ET.parse(f'alto/p{p:03d}.xml').getroot().iter():
            if tag(tl)!='TextLine': continue
            ss=[(s.get('CONTENT'),[int(s.get(k)) for k in('HPOS','VPOS','WIDTH','HEIGHT')]) for s in tl.iter() if tag(s)=='String' and s.get('HPOS')]
            L.append(dict(box=[int(tl.get(k)) for k in('HPOS','VPOS','WIDTH','HEIGHT')],txt=' '.join(s[0] for s in ss),ss=ss))
        _c[p]=L
    return _c[p]
def norm(s): return re.sub(r'[^0-9A-Za-z§]','',s)
def locate(r):
    try: p=int(r['page']); assert p>0
    except: return None
    L=lines(p); ctx=r['context'].strip(); k=norm(r['ocr'].split(' / T')[0])
    m=re.match(r'N\. ?(\d+)',ctx); start=None
    if m:
        for i,l in enumerate(L):
            if re.match(r'^[NnIl]\W*'+m.group(1)+r'\b',l['txt'].strip()): start=i;break
    if start is None:
        best=-1
        for i,l in enumerate(L):
            t=norm(l['txt']); s=(k in t)*2+(norm(ctx)[:12] in t if ctx else 0)
            if s>best: best,start=s,i
        if best<=0: return None
    blk=[L[start]]; x0=L[start]['box'][0]
    for l in L[start+1:start+6]:
        if not m: break
        if abs(l['box'][0]-x0)>400 or abs(l['box'][1]-blk[-1]['box'][1])>200: break
        if re.match(r'^[NnIl]\W*\d',l['txt'].strip()): break
        blk.append(l)
    tok=k[:5]; hit=None
    for l in blk:
        for c,b in l['ss']:
            if tok and norm(c).startswith(tok[:max(2,len(norm(c)))]) and tok.startswith(norm(c)[:3]): hit=b;break
        if hit: break
    return p,blk,hit
if __name__=='__main__':
    out=[];cur=[]
    for i,r in enumerate(rows):
        lab=f"#{i+1} {r['part']} p{r['page']} c{r['col']} {r['field']} OCR:{r['ocr']}  now:{r['chosen']}"
        loc=locate(r)
        if loc:
            p,blk,hit=loc
            x=min(l['box'][0] for l in blk)-10; y=blk[0]['box'][1]-10
            X=max(l['box'][0]+l['box'][2] for l in blk)+10; Y=max(l['box'][1]+l['box'][3] for l in blk)+10
            im=Image.open(f"img/p{p:03d}.jpeg").convert('RGB')
            if hit:
                d=ImageDraw.Draw(im); a,b,w,h=hit; d.rectangle((a-4,b-4,a+w+4,b+h+4),outline='red',width=4)
            im=im.crop((x,y,X,Y)); s=min(1,1100/im.width); im=im.resize((int(im.width*s),int(im.height*s)))
        else: im=Image.new('RGB',(600,40),'#fdd')
        c=Image.new('RGB',(1120,im.height+30),'white'); d=ImageDraw.Draw(c); d.text((5,2),lab[:105],fill='blue',font=F); c.paste(im,(5,28)); cur.append(c)
        if sum(x.height for x in cur)>1500: out.append(cur);cur=[]
    if cur: out.append(cur)
    for n,cs in enumerate(out):
        S=Image.new('RGB',(1120,sum(c.height for c in cs)),'white'); y=0
        for c in cs: S.paste(c,(0,y)); y+=c.height
        S.save(f'tmp/sc/s{n:02d}.png')
    print(len(out))
