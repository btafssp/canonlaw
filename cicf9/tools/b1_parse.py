"""Batch parser: Kraken lines + Tesseract digits-only -> structured records b1/pNNN.json.
Numbers: Kraken is primary; Tesseract confirms. '§' that Kraken reads as 5/8/S is recovered.
Each ref list is resolved by (1) agreement, (2) rules (range 1-2414, ascending, § 1-9), (3) flag."""
import json, os, re, sys, statistics
W=os.environ.get('CICF9_WORK',os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SECT=set('5 8 S $ § s 9 6 ó'.split())
def ln(p): return json.load(open(f'{W}/lines/p{p:03d}.json'))
def tw(p): return json.load(open(f'{W}/tess/p{p:03d}.json'))
NUMFIX=str.maketrans({'I':'1','l':'1','|':'1','i':'1','o':'0','O':'0','ó':'6'})
# ---------- ref-list parsing ----------
def parse_refs_tess(s):
    """'781 § 1; 782 § 1, 2;' -> [(781,[1]),(782,[1,2])] or None"""
    s=s.translate(NUMFIX).replace('$','§')
    out=[]
    for part in re.split(r';|:',s):
        part=part.strip(' .,-()')
        if not part: continue
        m=re.fullmatch(r'(\d{1,4})\s*(?:§\s*([\d ,]+))?',part)
        if not m: return None
        ss=[int(x) for x in re.findall(r'\d',m[2] or '')] if m[2] and ',' in (m[2] or '') else [int(x) for x in re.findall(r'\d+',m[2] or '')]
        out.append((int(m[1]),ss))
    return out
def kr_candidates(s):
    """Kraken ref text -> list of candidate parses (§ recovered)."""
    s=s.translate(NUMFIX)
    parts=[p.strip(' .-') for p in re.split(r';|:',s) if p.strip(' .-,')]
    per=[]
    for part in parts:
        toks=re.findall(r'\d+|[§S$s]',part.replace(',',' , '))
        toks=[t for t in re.findall(r'\d+|[§S$s]|,',part)]
        c=[]
        flat=''.join(t if t!=',' else ',' for t in toks)
        # options: first digit-run = canon (maybe glued with § marker + §no)
        def opts(flat):
            res=[]
            m=re.fullmatch(r'(\d+)(?:[§S$s]?)?((?:\d(?:,\d)*)?)',flat)
            # generic: try every split canon | marker | §digits
            for i in range(1,min(4,len(flat))+1):
                can=flat[:i]
                if not can.isdigit(): continue
                rest=flat[i:]
                if rest=='' : res.append((int(can),[])); continue
                if rest[0] in '58S$§s9' and re.fullmatch(r'\d(?:,\d)*',rest[1:] or 'x'):
                    res.append((int(can),[int(x) for x in rest[1:].split(',')]))
            return res
        ws=part.split()
        if ws and re.fullmatch(r'\d{1,4}',ws[0]) and int(ws[0])<=2414:
            rest=''.join(ws[1:])
            if rest=='': o=[(int(ws[0]),[])]
            elif rest[0] in '58S$§s9' and re.fullmatch(r'\d(?:,\d)*',rest[1:] or 'x'): o=[(int(ws[0]),[int(x) for x in rest[1:].split(',')])]
            elif re.fullmatch(r'\d(?:,\d)*',rest): o=[(int(ws[0]),[int(x) for x in rest.split(',')])]  # marker dropped
            else: o=[None]
        else: o=opts(flat.replace(' ',''))
        per.append(o or [None])
    return per
def ok_list(lst):
    prev=0
    for it in lst:
        if it is None: return False
        c,ss=it
        if not 1<=c<=2414 or c<=prev: return False
        if any(not 1<=x<=9 for x in ss) or ss!=sorted(set(ss)): return False
        prev=c
    return True
def fmt_refs(lst): return '; '.join(f'{c}'+(f' § {", ".join(map(str,ss))}' if ss else '') for c,ss in lst)
def choose_kr(per):
    """pick per item the candidate consistent with ascending order (greedy, prefer 4-digit canon)."""
    out=[];prev=0
    for o in per:
        good=[x for x in o if x and 1<=x[0]<=2414 and x[0]>prev]
        x=max(good,key=lambda t:(len(str(t[0])),-len(t[1]))) if good else (o[0] if o else None)
        out.append(x); prev=x[0] if x else prev
    return out
# ---------- page layout ----------
def tess_text_for(words,l):
    yc=(l['y0']+l['y1'])/2
    ws=[w for w in words if w['y0']-15<=yc<=w['y1']+15 and w['x0']>=l['x0']-40 and w['x1']<=l['x1']+60]
    ws.sort(key=lambda w:w['x0']); return ' '.join(w['text'] for w in ws)
ENTRY=re.compile(r'^\s*([cC]|N|e)\s*[.,]\s*\S')
# Tabella B entries that do not start with c./N.: Trent 'sess. ..', Regulae iuris 'Reg. ..', councils 'Actio ..'
ENTRY2=re.compile(r'^\s*(sess|Sess|Reg|Actio)\s*[.,]?(\s|(?<=[.,])[IVXL\d])')
ENTRY3=re.compile(r'^\s*([-—–]\s*[cC]\s*[.,]?\s*\d|[cC]\s+\d+\s*,|caun\.)')
CANCONT=re.compile(r'^\s*[-—–]?\s*[cC]an\.\s*\d')
def classify(t):
    if ENTRY.match(t) or ENTRY2.match(t) or ENTRY3.match(t): return 'entry'
    if CANCONT.match(t): return 'cont'   # second line of a wrapped entry: 'can. 1323 § 1'
    letters=re.sub(r'[§S5s]','',t)
    if not re.search(r'[A-Za-z]{2,}',letters): return 'cont'
    return 'h'
def page(p):
    L=ln(p); T=tw(p); sx=T['split_x']; H=max(l['y1'] for l in L)
    heights=statistics.median([l['y1']-l['y0'] for l in L])
    cols={'L':[], 'R':[]}; hdr=[]
    top=min(l['y0'] for l in L)
    for l in L:
        if l['y0']<top+90: hdr.append(l); continue
        side='L' if (l['x0']+l['x1'])/2<sx else 'R'
        cols[side].append(l)
    if not cols['L'] or not cols['R']:  # bad Tesseract split: fall back to the body's horizontal midpoint
        body=cols['L']+cols['R']; sx=(min(l['x0'] for l in body)+max(l['x1'] for l in body))/2
        cols={'L':[l for l in body if (l['x0']+l['x1'])/2<sx],'R':[l for l in body if (l['x0']+l['x1'])/2>=sx]}
    nums=[int(x) for h in sorted(hdr,key=lambda l:l['x0']) for x in re.findall(r'\d{1,3}',h['text'].translate(NUMFIX))]
    recs=[]
    for side in 'LR':
        C=sorted(cols[side],key=lambda l:l['y0'])
        if not C: continue
        # footer folio: last line digits only and short
        if re.fullmatch(r'\s*\d{1,3}\s*',C[-1]['text'].translate(NUMFIX)) and C[-1]['x1']-C[-1]['x0']<200: C=C[:-1]
        left=min(l['x0'] for l in C)
        recs.append(dict(t='col',side=side))
        for l in C:
            t=l['text'].strip(); k=classify(t)
            small=(l['y1']-l['y0'])<0.78*heights and len(t)>25
            if small and k!='entry': k='note'
            tt=tess_text_for(T[side],l)
            recs.append(dict(t=k,text=t,tess=tt,box=[l['x0'],l['y0'],l['x1'],l['y1']],indent=l['x0']-left))
    return dict(p=p,header_nums=nums,recs=recs)
if __name__=='__main__':
    for p in map(int,sys.argv[1:]):
        json.dump(page(p),open(f'{W}/b1/p{p:03d}.raw.json','w'),ensure_ascii=False,indent=0)
