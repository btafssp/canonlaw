import json,re,sys,difflib,xml.etree.ElementTree as ET
from PIL import Image,ImageDraw
spec=json.load(open('tmp/spec09.json')); outd='tmp/strips09'
import os; os.makedirs(outd,exist_ok=True)
def tag(e): return e.tag.split('}')[-1]
cache={}
def lines(p):
  if p in cache: return cache[p]
  r=ET.parse(f'alto/p{p:03d}.xml').getroot(); L=[]
  for tl in r.iter():
    if tag(tl)!='TextLine': continue
    gl=[]
    for s in tl.iter():
      if tag(s)=='Glyph':
        gl.append([s.get('CONTENT'),int(s.get('HPOS')),int(s.get('VPOS')),int(s.get('WIDTH')),int(s.get('HEIGHT'))])
    for a,b in zip(gl,gl[1:]):
      if a[3]<5: a[3]=max(12,min(int(a[4]*0.5),b[1]-a[1]-2))
    if gl and gl[-1][3]<5: gl[-1][3]=30
    txt=' '.join(s.get('CONTENT') for s in tl.iter() if tag(s)=='String')
    L.append(dict(txt=txt,gl=gl,box=[int(tl.get(k)) for k in('HPOS','VPOS','WIDTH','HEIGHT')]))
  cache[p]=L; return L
rep=[]
for it in spec:
  L=lines(it['page']); hint=it['hint'] or it['K']
  sc=[difflib.SequenceMatcher(None,hint[:40],l['txt'][:len(hint[:40])+5]).ratio() for l in L]
  i=max(range(len(L)),key=lambda k:sc[k])
  # extend downward in same column while K digits not covered
  kd=re.sub(r'\D','',it['K']); sel=[L[i]]
  x0=L[i]['box'][0]
  cand=sorted([l for l in L if abs(l['box'][0]-x0)<400 and l['box'][1]>L[i]['box'][1]],key=lambda l:l['box'][1])
  def cov(sel):
    sd=re.sub(r'\D','',''.join(l['txt'] for l in sel))
    return sum(b.size for b in difflib.SequenceMatcher(None,kd,sd,autojunk=False).get_matching_blocks())/max(1,len(kd))
  while kd and cov(sel)<0.9 and cand and len(sel)<12:
    sel.append(cand.pop(0))
  # if the matched line is short label line, include the next line anyway for refs
  bx=[l['box'] for l in sel]
  X0=min(b[0] for b in bx)-40;Y0=min(b[1] for b in bx)-25;X1=max(b[0]+b[2] for b in bx)+40;Y1=max(b[1]+b[3] for b in bx)+25
  im=Image.open(f'img/p{it["page"]:03d}.jpeg').convert('RGB')
  ov=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(ov)
  gl=[g for l in sel for g in l['gl']]
  stream=''.join(g[0] if g[0].isdigit() else ' ' for g in gl)
  hits=0
  for num in it['doubt']:
    for m in re.finditer(r'(?<!\d)'+num,stream):
      for j in range(m.start(),m.end()):
        if gl[j][0] in '09' or not re.search('[09]',num):
          c,x,y,w,h=gl[j]; d.rectangle([x-4,y-4,x+w+4,y+h+4],outline=(220,0,0,255),width=4,fill=(255,0,0,50)); hits+=1
      break
    else:
      # fallback: misread forms (K may have 0 where 9, etc.)
      alt=''.join('[09]' if ch in '09' else ch for ch in num)
      m=re.search(r'(?<!\d)'+alt,stream)
      if m:
        for j in range(m.start(),m.end()):
          if num[j-m.start()] in '09' or not re.search('[09]',num):
            c,x,y,w,h=gl[j]; d.rectangle([x-4,y-4,x+w+4,y+h+4],outline=(220,0,0,255),width=4,fill=(255,0,0,50)); hits+=1
  im=Image.alpha_composite(im.convert('RGBA'),ov).convert('RGB')
  im.crop((max(0,X0),max(0,Y0),X1,Y1)).save(f'{outd}/{it["n"]}.png')
  rep.append((it['n'],len(sel),hits,len(it['doubt'])))
for r in rep: print(*r)
