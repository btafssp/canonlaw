"""Tab. D (Loca) + Tab. E (Personae), pp 233-312 -> src-b2/D.txt and src-b2/E.txt (pilot format).
Headings: numbered ones by pattern (TOC levels); unnumbered centred ones: bold -> #sb, italic -> #pl
(stroke-width test: mean dark run length >= 5.0 px = bold; calibrated on the pilot pp 231/233).
N. lists: Kraken + Tesseract, ascending 1..6464 (Tab. B range), old-style confusions, glyph check -> b2_num.fix_seq.
Log: logs/b2-autoresolved.tsv parts D/E."""
import re, sys, json, pathlib
import numpy as np
from PIL import Image
W=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(W/'tools'))
import b2_num as NUM, b2_glyph as G
from b1_parse import tess_text_for
NMAX=6464; NOTOC=False
def stroke(im,l):
    a=im[l['y0']:l['y1'],l['x0']:l['x1']]<110; runs=[]
    for row in a[::2]:
        d=np.diff(np.concatenate([[0],row.astype(int),[0]])); runs+=list(np.where(d==-1)[0]-np.where(d==1)[0])
    return float(np.mean(runs)) if runs else 0
TWS={}
PATCH={(260,'(V, 9)'):'c. 5, X (V, 9)',(257,'9)'):None}
PATCHP={}
POST={(242,'c. 4, , 5'):'c. 4, X (I, 6)',(257,'c. 6, 9)'):'c. 6, X (V, 9)'}
def columns(p):
    J=json.load(open(W/f'lines/p{p:03d}.json'))
    d=json.load(open(W/f'tess/p{p:03d}.json')); TW=d['L']+d.get('R',[]); TWS[p]=TW
    nums=sorted([l for l in J if l['y0']<560 and re.fullmatch(r'\d{2,3}',l['text'].strip())],key=lambda l:l['x0'])
    mid=(nums[0]['x0']+nums[-1]['x1'])/2 if len(nums)>=2 else 1170
    _B=[l for l in J if l['y0']>=470]
    _c=lambda x:sum(1 for l in _B if l['x0']<x<l['x1'])
    _xs=range(1000,1750,5); _m=min(_c(x) for x in _xs); _g=[x for x in _xs if _c(x)==_m]
    mid=min(_g,key=lambda x:abs(x-mid))   # whitespace gutter between the columns
    c0=2*p-53   # D/E: col = 2p-53 (pp 233-312 -> cols 413-572)

    body=[l for l in J if l['y0']>=470 and l not in nums and not (l['y0']>=3440 and re.fullmatch(r'[\d\s—–-]*|.*Vol\.? ?IX\.?',l['text'].strip()))
          ]
    sb=[]
    for l in body:
        m=re.match(r'^(.*?[,.])\s+((?:N|c|C)\.\s.*)$',l['text'].strip())
        if l['x0']<mid-100 and l['x1']>mid+100 and m and not hlevel(normh(l['text'].strip())):
            xs=l['x0']+(l['x1']-l['x0'])*len(m[1])/len(l['text'].strip())
            sb+= [dict(l,text=m[1],x1=xs,wc=[]),dict(l,text=m[2],x0=max(xs,mid+60),wc=[])]
        else: sb.append(l)
    body=sb
    sb=[]
    for l in body:
        m=re.match(r'^(.*?[A-Z]{3,}.*?)\s+((?:[cC]\.|N\.)\s?[\dS].*)$',l['text'].strip())
        if m and l['x0']<mid-150 and l['x1']>mid+150 and hlevel(normh(m[1])):
            xs=l['x0']+(l['x1']-l['x0'])*len(m[1])/len(l['text'].strip())
            sb+=[dict(l,text=m[1],x1=xs,wc=[]),dict(l,text=m[2],x0=max(xs,mid+60),wc=[])]
        else: sb.append(l)
    body=sb
    span=[l for l in body if l['x0']<mid-150 and l['x1']>mid+150 and hlevel(normh(l['text'].strip())) in ('#tabtitle','#h2','#h3')]
    cols=[sorted([l for l in body if l not in span and ((l['x0']+l['x1'])/2<mid)==s],key=lambda l:l['y0']) for s in (True,False)]
    def same(a,b):
        h=min(a['y1']-a['y0'],b['y1']-b['y0']); yc=lambda z:(z['y0']+z['y1'])/2
        return abs(yc(a)-yc(b))<0.35*max(h,40) and (a['x1']<=b['x0']+10 or b['x1']<=a['x0']+10)
    for i,c in enumerate(cols):
        rows=[]
        for l in c:
            r=next((r for r in rows[-3:] if all(same(l,z) for z in r)),None)
            (r.append(l) if r is not None else rows.append([l]))
        m=[]
        for r in rows:
            r.sort(key=lambda z:z['x0'])
            while len(r)>1:
                lt=r[0]['text'].strip(); rt=r[1]['text'].strip()
                if kind(lt) in('r','n') and not re.match(r'^(S\. )?[A-Z][a-z]',rt):
                    if re.fullmatch(r'[NIxX]',rt) and len(r)>2: rt='X'
                    a,b=r[0],r[1]; r[0:2]=[dict(a,text=lt+' '+rt,x1=max(a['x1'],b['x1']),y1=max(a['y1'],b['y1']),wc=(a.get('wc') or [])+(b.get('wc') or []))]
                else: break
            m.extend(sorted(r,key=lambda z:z['y0']))
        m.sort(key=lambda z:z['y0'])
        cols[i]=m
    for l in [l for c in cols for l in c]+span: l['ts']=tess_text_for(TW,l)
    return c0,span,cols,mid
def kind(t):
    if re.match(r'^[NV]\s?[.,]?\s*\d',t): return 'n'
    if re.match(r'^[cC]{1,2}\s?[.,]\s*([\dIl]|un\.)',t) or re.match(r'^[cC]{1,2}\s+\d',t) or re.match(r'^(Reg|sess|Sess|Clem|Extrav|Bull|Const)\b',t): return 'r'
    if t.startswith('Vide'): return 'v'
    if re.match(r'^[\d\s,.;§–—-]+$',re.sub(r'(?<=\d)[Il]|[Il](?=\d)','1',t)): return 'c'
    return 'h'
def hlevel(t):
    if re.match(r'^[A-G] – TABELLA',t): return '#tabtitle'
    if re.match(r'^C – [A-Z]{4}',t): return '#h4'
    if re.match(r'^[IVX]+\.? – ',t): return '#h2'
    if re.match(r'^\d+\.? – [A-Z«]{3,}[A-Z «»,.]*$',t): return '#h3'
    if re.match(r'^[a-h]\.? – ',t): return '#h4'
    if re.match(r'^[αβγδεζηθ]\.? – ',t): return '#h5'
    if re.match(r'^\d+\.? – ',t): return '#st'
    return None
def normh(t):
    t=re.sub(r'\bS\. Toannis',r'S. Ioannis',t)
    t=re.sub(r'^[«a]\s*[—–-]\s*(?=[A-Z]{3})','α – ',t)
    t=re.sub(r'^([IVX]+|\d+|[a-hαβγδεζηθ]|[A-G])\.?\s*[—–-]\s*',r'\1 – ',t)
    return t.replace(' seu ',' <span class="rg">seu</span> ') if hlevel(t)=='#st' else t
def seps_of(s):
    s=re.sub(r'^[NV]\s?[.,]\s*','',s.strip())
    parts=re.split(r'[\dIlOoSsBg]*\d[\dIlOoSsBg]*',s)[1:-1]
    return ['-' if re.search('[–—-]',x) else ', ' for x in parts]
def nums_of(s):
    s=re.sub(r'^[NV]\s?[.,]\s*','',s.strip())
    return [x.translate(NUM.NUMFIX) for x in re.findall(r'[\dIlOoSsBg]+',s) if any(c.isdigit() for c in x)]
def cls_mid(ref,b,p):
    t,bt,xh,_=ref; I=G.img(p); x0,x1=b[0],b[1]
    dn=I[int(bt+.13*xh)+1:int(bt+.75*xh)+1,x0:x1].any(1).sum()
    up=I[int(t-.75*xh):int(t-.13*xh),x0:x1].any(1).sum(); z=.12*xh
    if dn>=2*z and dn>=3*up: return 'd'
    if up>=2*z and up>=3*dn: return 'a'
    if dn<=z and up<=z: return 'x'
    return None
TPL={}
def crop(ref,b,p):
    t,bt,xh,_=ref; I=G.img(p)
    a=I[max(0,int(t-.8*xh)):int(bt+.8*xh),b[0]:b[1]].astype(float)
    if a.size==0 or a.sum()==0: return None
    im=Image.fromarray((a*255).astype(np.uint8)).resize((20,40)); v=np.asarray(im,float).ravel()
    v=v-v.mean(); n=np.linalg.norm(v); return v/n if n else None
def harvest(p,line_box,token):
    line=G.find_line(p,line_box); ref=G.line_refs(p,line)
    if not ref: return
    flat=[(c,b) for wd in ref[3] for c,b in wd if c.isdigit()]
    ds=''.join(c for c,_ in flat); k=ds.find(token)
    if k<0 or ds.count(token)!=1: return
    for c,b in flat[k:k+len(token)]:
        if b is None or len(TPL.get(c,[]))>=60: continue
        v=crop(ref,b,p)
        if v is not None: TPL.setdefault(c,[]).append(v)
def glyph_for(p,boxes):
    def g(i,cands):
        a=cands[0]
        if any(len(a)!=len(b) or sum(x!=y for x,y in zip(a,b))!=1 for b in cands[1:]): return None
        di=[j for j,(x,y) in enumerate(zip(a,cands[1])) if x!=y][0]
        for bx in boxes:
            line=G.find_line(p,bx); ref=G.line_refs(p,line)
            if not ref: continue
            flat=[(c,b) for wd in ref[3] for c,b in wd if c.isdigit()]
            ds=''.join(c for c,_ in flat); hits=[m.start() for m in re.finditer('(?='+a+')',ds)]
            if len(hits)!=1: continue
            b=flat[hits[0]+di][1]
            if b is None: return None
            v=crop(ref,b,p)
            if v is None: return None
            sc={c[di]:np.mean(sorted([float(v@t) for t in TPL.get(c[di],[])])[-10:] or [0]) for c in cands}
            r=sorted(sc.items(),key=lambda x:-x[1])
            if len(TPL.get(r[0][0],[]))>=8 and r[0][1]-r[1][1]>=0.03:
                return [c for c in cands if c[di]==r[0][0]][0]
            return None
        return None
    return g
import difflib
PRE=['γ. – Peninsula Hispanica cum insulis adiacentibus|','13. Hispania|','14. Lusitania (Portugallia)|']
def toc_entries():
    T=[l.split('|')[0] for l in PRE+(W/'src-b2/TOC.txt').read_text().splitlines() if l and not l.startswith('@')]
    i=T.index('E. – TABELLA PERSONARUM, AD QUAS CODICIS IURIS CANONICI FONTES REFERUNTUR'); j=[k for k,x in enumerate(T) if x.startswith('F. –')][0]
    def parse(x):
        m=re.match(r'^([IVX]+|\d+|[a-hαβγδ])\.( –)? (.*?):?$',x)
        lab,dash,name=m[1],m[2],m[3]
        if re.fullmatch('[IVX]+',lab): lv='#h2'
        elif lab.isdigit(): lv='#h3' if dash else '#st'
        elif lab in 'αβγδ': lv='#h5'
        else: lv='#h4'
        return lv,lab,name
    return {'D':[parse(x) for x in T[:i]],'E':[parse(x) for x in T[i+1:j]]}
def core(x): return re.sub(r'<[^>]+>|[^a-zà-ÿ ]','',x.lower()).strip()
def tocfix(res):
    TOC=toc_entries()
    R=lambda x,y: difflib.SequenceMatcher(None,core(x),core(y)).ratio()
    for k in res:
        T=TOC[k]; ptr=0; L=res[k]; used=set()
        for i,l in enumerate(L):
            m=re.match(r'^#(h[2-5]|st|sb|pl) (.*)$',l)
            if not m: continue
            tag,txt=m[1],m[2]
            mm=re.match(r'^(\S{1,4}) – (.*)$',txt)
            name=(mm[2] if mm else txt).split('|')[0]
            if tag in('sb','pl'):
                c=[q for q in range(ptr,min(len(T),ptr+3)) if q not in used and R(re.sub(r'^\W*\w{0,2}\W+','',name),T[q][2])>=0.85]
                if not c: continue
                q=c[0]
            else:
                sc=[(R(name,T[q][2])-0.002*abs(q-ptr),q) for q in range(len(T)) if q not in used]
                if not sc: continue
                r,q=max(sc)
                if r<0.6:
                    NUM.log(0,'',f'heading {k}',txt,txt,'unmatched in TOC (kept)',0.5); continue
            used.add(q); ptr=max(ptr,q+1)
            lv,lab,tn=T[q]
            if lv=='#st' and name.isupper(): lv='#h3'
            if lv=='#st': nm=tn.replace(' seu ',' <span class="rg">seu</span> ')
            else: nm=(name+' '+' '.join((mm[2] if mm else txt).split('|')[1:])).strip() if name.isupper() else tn.upper()
            new=f'{lv} {lab} – {nm}'
            if new!=l: NUM.log(0,'',f'heading {k}',l,new,'cross-ref (TOC)',0.9)
            L[i]=new
        for q in range(len(T)):
            if q not in used: NUM.log(0,'',f'heading {k}',T[q][1]+' '+T[q][2],'(not found)','TOC entry without heading in text',0.5)
def run(pages):
    for p in pages:
        for l in json.load(open(W/f'lines/p{p:03d}.json')):
            if l['text'].startswith('N.') and min(l['wc'] or [0])>0.99:
                for tok in nums_of(l['text']):
                    if len(tok)==4: harvest(p,[l['x0'],l['y0'],l['x1'],l['y1']],tok)
    out=[]; fnq=[]; stats={}
    for p in pages:
        im=np.asarray(Image.open(W/f'img/p{p:03d}.jpeg').convert('L'))
        c0,span,cols,mid=columns(p)
        out.append(f'@p {p}')
        ys=sorted(span,key=lambda z:z['y0']); bd=[-1]+[z['y0'] for z in ys]+[1e9]; segs=[]
        for bi in range(len(bd)-1):
            if bi>0: segs.append(('S',ys[bi-1]))
            for ci in (0,1):
                part=[l for l in cols[ci] if bd[bi]<=l['y0']<bd[bi+1]]
                if part or bi==0: segs.append(('C',ci,part))
        marked=set()
        for sg in segs:
            if sg[0]=='S': out.append(('H',normh(sg[1]['text'].strip()),sg[1],p)); continue
            _,ci,col=sg
            if ci not in marked: out.append(f'#col {c0+ci}'); marked.add(ci)
            x0=min((l['x0'] for l in cols[ci]),default=0); fn=False
            for l in col:
                t=l['text'].strip().replace('¬ ','¬')
                if not t or re.fullmatch(r'[—–-]+',t): continue
                if re.match(r'^\d\s+[A-Z][a-z]',t) and l['y0']>2400: fn=True; out.append(('FN',t,l,p)); continue
                if fn: out.append(('FNC',t,l,p)); continue
                if re.fullmatch(r'[\d\s.,]{1,3}',t) or (re.fullmatch(r'\d{4}',t) and not (out and isinstance(out[-1],tuple) and out[-1][0]=='n')): continue   # specks / stray marks
                pv=next((o for o in reversed(out) if isinstance(o,tuple)),None)
                if pv and pv[1].count('(')>pv[1].count(')') and pv[0] in('pl','sb','p'):
                    i=max(j for j,o in enumerate(out) if o is pv); out[i]=(pv[0],pv[1]+' '+t,pv[2],p); continue
                t=re.sub(r'^[cC]\.\s?S(\d)',r'c. 5\1',t)
                if re.match(r'^(X\s*)?\(|^\d+\)$',t) and l['x0']>x0+60:
                    tt=tess_text_for(TWS[p],dict(l,x0=x0-5)).strip()
                    if re.match(r'^[cC][.,]\s*\d',tt):
                        NUM.log(p,c0+ci,'ref',t,tt,'tesseract (segment missing in kraken)',0.7); t=tt
                if (p,t) in PATCH:
                    nt=PATCH[(p,t)]; NUM.log(p,c0+ci,'ref',t,nt,'image check (segment lost in OCR)',0.9)
                    if nt is None: continue
                    t=nt
                if (p,t[:5]) in PATCHP and l['x1']<PATCHP[(p,t[:5])][0]:
                    nt=PATCHP[(p,t[:5])][1]; NUM.log(p,c0+ci,'ref',t,nt,'image check (segment lost in OCR)',0.9); t=nt
                if t.startswith('Concili'):
                    out.append(('pl',t,l,p)); continue
                k=kind(t); centred=l['x0']>x0+80 and k=='h'
                if k=='h' and hlevel(normh(t)): centred=True
                lt=next((o for o in reversed(out) if isinstance(o,tuple)),None)
                if k=='c' and lt and lt[0] in('n','v') and (l['x0']>x0+50 or (out and isinstance(out[-1],str))):
                    i=max(j for j,o in enumerate(out) if o is lt); out[i]=(lt[0],lt[1]+' '+t,(lt[2] if isinstance(lt[2],list) else [lt[2]])+[l],lt[3]); continue
                if (k=='h' and not centred and out and isinstance(out[-1],tuple) and out[-1][0] in('n','r','v','p')):
                    if isinstance(out[-1],tuple):
                        a=out[-1]; out[-1]=(a[0],(a[1][:-1] if a[1].endswith('¬') else a[1]+' ')+t,a[2]+[l] if isinstance(a[2],list) else [a[2],l],p); continue
                if k=='h':
                    prev=out[-1] if out and isinstance(out[-1],tuple) else None
                    if t.isupper() and lt and lt[0]=='H' and out and isinstance(out[-1],str): prev=lt
                    if prev and prev[0]=='H' and prev[1].isupper() and t.isupper() and not hlevel(normh(t)) and not prev[1].endswith('¬'):
                        i=max(j for j,o in enumerate(out) if o is prev); out[i]=(prev[0],prev[1]+' '+t,prev[2],p); continue
                    if prev and prev[0] in('H','sb','pl') and (prev[1].endswith('¬') or (t[:1].islower() and not hlevel(normh(t)))) :
                        out[-1]=(prev[0],(prev[1][:-1] if prev[1].endswith('¬') else prev[1]+'|')+t,prev[2],p); continue
                    lv=hlevel(normh(t))
                    if lv: out.append(('H',normh(t),l,p)); continue
                    sw=stroke(im,l)
                    out.append(('sb' if sw>=5.0 else 'pl',t,l,p)); continue
                out.append((k if k!='h' else 'p',t,[l],p))
    # emit
    res={'D':[], 'E':[]}; cur='D'; fns={'D':[], 'E':[]}; col=None
    for it in out:
        if isinstance(it,str):
            if it.startswith('#col'): col=int(it[5:])
            if it.startswith('#col') and col>=501 and cur=='D' : pass
            res[cur].append(it) if it.startswith('#col') else None; continue
        tag,t,l,p=it
        if tag=='H':
            lv=hlevel(t)
            if lv=='#tabtitle':
                if t.startswith('E'): cur='E'; res['E'].append(f'#col {col}')
                res[cur].append('#tabtitle '+t); continue
            res[cur].append(f'{lv} {t}'); continue
        if tag in('sb','pl'):
            t=t.replace(' seu ',' <span class="rg">seu</span> ')
            t=re.sub(r'(\w), et aliarum$',r'\1. et aliarum',t); t=t[:1].upper()+t[1:]
            if t.startswith('Concili'): t=re.sub(r'\s(\(aa?\..*\))$',r' <span class="rg">\1</span>',t)
            res[cur].append(f'#{tag} {t}'); continue
        if tag=='FN': fns[cur].append([t.split(' ',1)[0],t.split(' ',1)[1]]); continue
        if tag=='FNC':
            if fns[cur]: f=fns[cur][-1]; f[1]=(f[1][:-1] if f[1].endswith('¬') else f[1]+' ')+t
            continue
        if tag=='n':
            ls=l if isinstance(l,list) else [l]
            kv=nums_of(t); tv=nums_of(' '.join(x['ts'] for x in ls))
            if len(tv)!=len(kv):
                al=[];j=0
                for a in kv:
                    m=next((k for k in range(j,min(len(tv),j+3)) if len(tv[k])==len(a) and sum(x!=y for x,y in zip(a,tv[k]))<=1),None)
                    if m is None: al.append(None)
                    else: al.append(tv[m]); j=m+1
                tv=[x if x else a for x,a in zip(al,kv)]
            for bx in ls[:1]: pass
            gl=glyph_for(p,[[x['x0'],x['y0'],x['x1'],x['y1']] for x in ls])
            if tv:
                for i,(a,b) in enumerate(zip(kv,tv)):
                    if a!=b and len(a)==len(b) and sum(x!=y for x,y in zip(a,b))==1:
                        g=gl(i,[a,b])
                        if g: NUM.log(p,col,'N.',f'K {a} / T {b}',g,'glyph (templates)',0.8); kv[i]=tv[i]=g
            vals=NUM.fix_seq(kv,1,NMAX,strict=True,tess=tv,glyph=gl,where=(p,col,'N.'))
            sp=seps_of(t)
            if len(sp)!=len(vals)-1: sp=[', ']*(len(vals)-1)
            res[cur].append('#n '+''.join(str(v)+(sp[i] if i<len(sp) else '') for i,v in enumerate(vals))); continue
        if tag=='r':
            t=re.sub(r'^C\.',r'c.',t)
            t0=t
            t=re.sub(r'^(cc?)\.\s*',r'\1. ',t)
            t=re.sub(r'^(cc?\. [\d, ]+?)[,.]?\s*[IN] \(',r'\1, X (',t)
            t=re.sub(r'^(cc?\. )([IlO\d][IlO\d,\- ]*?)(?=[,.]?\s+(?:X|C\.|D\.|\(|in|de|q))',lambda m:m[1]+re.sub(r'[Il]','1',m[2]).replace('O','0'),t)
            t=re.sub(r'^(cc?\. [\d\-, ]*\d)\.?\s+(X|C\.|D\.|\()',r'\1, \2',t)
            t=re.sub(r'\(([IVXL]+)[.,]?\s*(\d+[co]?)\)',lambda m:f'({m[1]}, {m[2].replace("c","0").replace("o","0")})',t)
            t=re.sub(r'^(cc?\. [\d, ]+?)\.\s',r'\1, ',t)
            t=re.sub(r'\bIl\b','II',t); t=re.sub(r'^cc[.,]',r'cc.',t)
            t=re.sub(r'\b(de (?:cons|poen|pen)\.)',r'<i>\1</i>',t)
            t=re.sub(r',\s*[xX]\.?\s*\(',', X (',t); t=re.sub(r'\(([IVX]+), s\)',r'(\1, 5)',t); t=re.sub(r'D\.([LXVI])',r'D. \1',t)
            if t.count('(')>t.count(')') and re.search(r'\d$',t): t+=')'
            t=re.sub(r'q\. [óo]$','q. 6',t); t=re.sub(r'q\. [sS]$','q. 5',t); t=re.sub(r'q\. [Il](?=$|\s|\.)','q. 1',t)
            t=re.sub(r'X\(',r'X (',t); t=re.sub(r'\bVI[eo°º]\b|\bVI[eo°º](?=[|\s]|$)','VIº',t)
            t=re.sub(r'(C\. [IVXL]+)[.,] [dGq]\. ',r'\1, q. ',t); t=re.sub(r'^c\. un\.,? X',r'c. un., X',t)
            if t!=t0: NUM.log(p,col,'ref',t0,t,'rules (ref form)',0.95)
            if (p,t) in POST: NUM.log(p,col,'ref',t,POST[(p,t)],'image check (segment lost in OCR)',0.9); t=POST[(p,t)]
            res[cur].append('#r '+t); continue
        if tag=='v':
            m=re.match(r'^Vide\s*[:.]\s*(.*)$',t)
            res[cur].append(f'Vide: <i>{m[1]}</i>' if m else t); continue
        res[cur].append('#p '+t)
    if not NOTOC: tocfix(res)
    for k in res:
        L=res[k]
        # footnote marks: trailing digit / superscript on a heading
        for i,f in enumerate(fns[k]):
            n=f[0]
            for j in range(len(L)-1,-1,-1):
                if re.match(r'#(h\d|st|sb|pl|tabtitle) ',L[j]) and re.search(r'(?<=[A-Za-z.])['+n+'¹]$|(?<=[A-Z])I$',L[j]):
                    L[j]=re.sub(r'(?<=[A-Za-z.])['+n+'¹I]$','',L[j])+f'[fn{n}]'; break
            else:
                NUM.log(0,'','footnote',f[1][:40],'appended at section end','unresolved (no mark found)',0.3)
            L.append(f'#fn {n} {f[1]}')
    return res
if __name__=='__main__':
    pages=[int(x) for x in sys.argv[1:]] or list(range(233,313))
    res=run(pages)
    for k in res: (W/f'src-b2/{k}.txt').write_text('\n'.join(res[k])+'\n')
    af=W/'logs/b2-autoresolved.tsv'
    if af.exists(): af.write_text(''.join(l for l in af.read_text().splitlines(True) if not l.startswith('D\t')))
    NUM.save('D'); print({k:len(v) for k,v in res.items()})
