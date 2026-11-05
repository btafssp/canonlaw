"""Index Tabellarum remainder (PDF p20 after 'Lusitania' .. p26) -> src-b2/TOC.txt"""
import re, sys
sys.path.insert(0,__import__('os').path.dirname(__file__))
from b2_layout import page
import b2_num as N
GREEK='αβγδε'
def norm_label(s):
    s=re.sub(r'\s*\.{2,}.*$','',s).strip()
    s=re.sub(r'^([A-Za-z0-9IVX]+)\.\s*[-—–]\s*',r'\1. – ',s)
    return s
out=[]; seq=[]
greek_i=0; lastnum=None
for p in range(20,27):
    d=page(p)
    for l in d['items']:
        t=l['text'].strip()
        if t.startswith('Index Tabellarum') or re.fullmatch(r'COL\.?¬?',t): continue
        m=re.match(r'^(.*?)[\s\.…]*(?<=[\s\.…])((?:[\dsSoOIl]{2,4})(?:\s*[-,]\s*[\dsSoOIl]{3})?|[\dsSoOIl]{6})\.?\s*$',t)
        if not m: m=re.match(r'^(.*\D)\s(\d{3}(?:[-,]\d{3})?)$',t)
        lab,cols=(m.group(1),m.group(2)) if m else (t,'')
        lab=norm_label(lab); cols=re.sub(r'\s','',cols)
        seq.append([p,lab,cols])
# join continuation lines (labels w/o number prefix following an uppercase heading)
J=[]
for p,lab,cols in seq:
    if J and not J[-1][2] and re.fullmatch(r'[\dsSoOIl]{3}([-,][\dsSoOIl]{3})?',lab): J[-1][2]=lab; continue
    if J and not J[-1][2] and not re.match(r'^([A-Za-z]|[IVX]+|\d+)\. ',lab):
        J[-1][1]=(J[-1][1].rstrip('¬')+('' if J[-1][1].endswith('¬') else ' ')+lab).strip(); J[-1][2]=cols; continue
    J.append([p,lab,cols])
# keep only what follows Lusitania (batch 1 ended there)
k=next(i for i,r in enumerate(J) if 'Regiones Occidentales' in r[1]); J=J[k:]
# Greek sub-letters: "Peninsula ..." under a region; item numbers restart in E
prevnum=None; region_g=0; inE=False
for r in J:
    lab=r[1]
    lab=re.sub(r'^[4a]\. – (Regiones|Asia|Africa|America)',r'a. – \1',lab); lab=re.sub(r'^I\. (Omnes fideles)',r'1. \1',lab); r[1]=lab
    if re.match(r'^[a-zA-Z]\. – (Regiones|Asia|Africa|America)',lab):
        r[1]=lab[0].lower()+lab[1:]; region_g=0
    if re.match(r'^[a-zA-Z0-9α-ω]\. – Peninsula',lab):
        g=GREEK[region_g]; region_g+=1
        if lab[0]!=g: N.log(r[0],'','toc-letter',lab[:2],g+'.','rules (Greek order under region)',0.95)
        r[1]=g+lab[1:]
    if lab.startswith('E. – TABELLA'): inE=True
    if inE: continue
    m=re.match(r'^(\d+)\. (?!– )',r[1])
    if m and r[1][len(m.group(0)):][:1].isupper() and not re.match(r'^\d+\. (Concilia|Decreta|Ceterae|Omn|Tertii|Confr|Sodal|Orientales|Armeni|Cophti|Graec|Italo|Syr|Slavi)',r[1]) or (m and prevnum is not None and abs(int(m.group(1))-prevnum)<4):
        n=int(m.group(1))
        if prevnum is not None and n!=prevnum+1 and n>prevnum-3:
            N.log(r[0],'','toc-itemno',str(n),str(prevnum+1),'rules (consecutive numbering)',0.95)
            r[1]=f'{prevnum+1}.'+r[1][len(m.group(1))+1:]; n=prevnum+1
        prevnum=n
# column numbers: starts are non-decreasing (slack 2) across the whole index; '490491'->'490,491'
rows=[]
for r in J:
    c=r[2].translate(N.NUMFIX)
    if not c: continue
    if re.fullmatch(r'\d{6}',c):
        a_,b_=c[:3],c[3:]; sep=',' if int(b_)==int(a_)+1 else '-'; N.log(r[0],'','toc-cols',c,a_+sep+b_,'rules (missing separator)',0.95,r[1]); c=a_+sep+b_
    parts=re.split(r'([-,])',c); rows.append((r,parts))
starts=N.fix_seq([p[0] for r,p in rows],405,622,strict=False,slack=2,wheres=[(r[0],'','toc-col start') for r,p in rows])
for (r,parts),fa in zip(rows,starts):
    b=parts[2] if len(parts)>2 else None
    if b:
        need=fa+1 if parts[1]==',' else None
        fb=int(b) if b.isdigit() else -1
        if (need and fb!=need) or (not need and not fa<fb<=fa+250):
            cs=[int(x) for x in N.subs(b) if (need and int(x)==need) or (not need and fa<int(x)<=fa+250)]
            nb=need if need else (cs[0] if len(cs)==1 else fb)
            N.log(r[0],'','toc-col end',b,str(nb),'rules (range pair)',0.9 if (need or len(cs)==1) else 0.4,r[1]); fb=nb
        r[2]=f'{fa}{parts[1]}{fb}'
    else: r[2]=str(fa)
txt=['@p 20']; lp=20
for p,lab,cols in J:
    if p!=lp: txt.append(f'@p {p}'); lp=p
    lab=lab.replace('IURIS CA¬ NONICL','IURIS CANONICI').replace(' :',':').replace('Acthiopia','Aethiopia').replace('CANONICL','CANONICI')
    txt.append(f'{lab}|{cols}')
open(N.W/'src-b2/TOC.txt','w').write('\n'.join(txt)+'\n'); N.save('TOC')
print('\n'.join(txt))
