"""Number check: final transcription (src/) vs Kraken (lines/) and Tesseract (tess/, tess_eng/ for Tab. A).
Principal numbers (>=10) are matched against each reader's tokens (multiset, prefix allowed when the
reader glued a misread § onto the number). Small numbers (§, c. 1-9) are checked by rules only.
Writes logs/numcheck.json and logs/numcheck.txt."""
import json, re, collections, sys
PAGES=dict(A=[27,28,29,30],B=[33,34],D=[229,230,231,232],F=[313,314,315,316])
def ocr_tokens(text):
    # normalise typical misreads inside number-ish tokens
    out=[]
    for w in re.split(r'[\s,;.:()\[\]\-–—»«]+', text):
        if not re.search(r'\d', w): continue
        w=w.translate(str.maketrans({'I':'1','l':'1','|':'1','r':'1','i':'1','o':'0','O':'0','g':'9','$':'§','S':'§'}))
        for run in re.findall(r'\d+', w): out.append(run)
    return out
def kraken_text(p): return "\n".join(l['text'] for l in json.load(open(f'lines/p{p:03d}.json')))
def tess_text(p, kind):
    d='tess_eng' if kind=='A' else 'tess'
    return open(f'{d}/p{p:03d}L.txt').read()+"\n"+open(f'{d}/p{p:03d}R.txt').read()
def parse_final(p, kind):
    """returns list of dicts: {n:int, role:str, ctx:str, rulefail:str|None}"""
    items=[]; lines=open(f'src/p{p:03d}.txt').read().splitlines()
    for li,ln in enumerate(lines):
        if ln.startswith('#col') or ln.startswith('#page') or ln.startswith('#tabtitle') or ln.startswith('#h') or ln.startswith('#fn') or ln in ('#can','#tb','#ix','#gap'): continue
        body=re.sub(r'^#\w+ ','',ln); body=re.sub(r'<[^>]+>|\[fn\d\]','',body)
        if kind=='A':
            m=re.match(r'(\d+)(?: § ([\d, ]+))?$',body)
            items.append(dict(n=int(m[1]),role='canon',ctx=body))
            for s in (m[2] or '').split(','):
                if s.strip(): items.append(dict(n=int(s),role='§',ctx=body))
        elif kind=='B':
            c,d,refs=body.split('|')
            items.append(dict(n=int(c.split()[1]),role='c.',ctx=body))
            for part in refs.split(';'):
                m=re.match(r'\s*(\d+)(?: § ([\d, ]+))?\s*$',part)
                items.append(dict(n=int(m[1]),role='canon',ctx=body))
                for s in (m[2] or '').split(','):
                    if s.strip(): items.append(dict(n=int(s),role='§',ctx=body))
        elif kind=='D':
            if ln.startswith('#n '):
                for x in re.findall(r'\d+',body): items.append(dict(n=int(x),role='N.',ctx=body[:40],li=li))
            elif ln.startswith('#r '):
                for x in re.findall(r'\d+',body): items.append(dict(n=int(x),role='ref',ctx=body))
            elif ln.startswith('#st '):
                items.append(dict(n=int(body.split()[0]),role='state no.',ctx=body))
            else:
                for x in re.findall(r'\d+',body): items.append(dict(n=int(x),role='other',ctx=body))
        elif kind=='F':
            for x in re.findall(r'\b\d{3}\b',body): items.append(dict(n=int(x),role='col',ctx=body,li=li))
    return items
def rules(kind, items, state):
    fails=[]
    if kind=='A':
        last_s=0
        for it in items:
            if it['role']=='canon':
                if not 1<=it['n']<=2414: fails.append((it,'canon out of 1-2414'))
                if it['n']<=state.get('lastcanon',0): fails.append((it,f"canon not ascending (prev {state.get('lastcanon')})"))
                state['lastcanon']=it['n']; last_s=0
            else:
                if not 1<=it['n']<=9: fails.append((it,'§ not 1-9'))
                if it['n']<=last_s: fails.append((it,'§ not ascending'))
                last_s=it['n']
    if kind=='B':
        prev=None
        for it in items:
            if it['role']=='c.': prev_c=0; last_s=0; continue
            if it['role']=='canon':
                if not 1<=it['n']<=2414: fails.append((it,'canon out of 1-2414'))
                if it['n']<=prev_c: fails.append((it,'canons in row not ascending'))
                prev_c=it['n']; last_s=0
            if it['role']=='§':
                if not 1<=it['n']<=9: fails.append((it,'§ not 1-9'))
                if it['n']<=last_s: fails.append((it,'§ not ascending'))
                last_s=it['n']
    if kind=='D':
        ctx=None; prev=0
        for it in items:
            if it['role']=='N.':
                if it['li']!=ctx: ctx=it['li']; prev=0
                if not 1<=it['n']<=6432: fails.append((it,'fons number out of range'))
                if it['n']<=prev: fails.append((it,'N. list not ascending'))
                prev=it['n']
    if kind=='F':
        ctx=None; prev=0
        for it in items:
            if it['li']!=ctx: ctx=it['li']; prev=0
            if not 405<=it['n']<=572: fails.append((it,'column ref outside 405-572'))
            if it['n']<=prev: fails.append((it,'refs in entry not ascending'))
            prev=it['n']
    return fails
def confirm(items, toks, kind):
    pool=collections.Counter(toks); glued=list(toks); res=[]
    for it in items:
        s=str(it['n'])
        if it['n']<10: res.append(None); continue
        if pool[s]>0: pool[s]-=1; res.append(True); continue
        # prefix allowed (reader glued a misread § or the next number); one use per OCR token
        hit=next((t for t in pool if pool[t]>0 and t.startswith(s) and len(t)>len(s)), None)
        if hit and kind in 'AB': pool[hit]-=1; res.append(True); continue
        res.append(False)
    return res
report=dict(pages={}, flagged=[])
state={}
tot=collections.Counter()
for kind,pages in PAGES.items():
    if kind!='A': state={}
    for p in pages:
        items=parse_final(p,kind)
        kt=ocr_tokens(kraken_text(p)); tt=ocr_tokens(tess_text(p,kind))
        ck=confirm(items,kt,kind); ct=confirm(items,tt,kind)
        fails=rules(kind,items,state); failids={id(i):r for i,r in fails}
        pg=collections.Counter()
        for it,a,b in zip(items,ck,ct):
            pg['numbers']+=1
            if it['n']>=10: pg['principal']+=1
            flag=[]
            if a is False: flag.append('Kraken disagrees')
            if b is False: flag.append('Tesseract disagrees')
            if id(it) in failids: flag.append('rule: '+failids[id(it)])
            if flag:
                pg['flagged']+=1
                if a is False and b is False: pg['both_disagree']+=1
                report['flagged'].append(dict(page=p,kind=kind,n=it['n'],role=it['role'],ctx=it['ctx'],why=flag))
            if a is False: pg['kraken_wrong']+=1
            if b is False: pg['tess_wrong']+=1
        report['pages'][p]=dict(pg); tot+=pg
report['total']=dict(tot)
# visual verdicts on every number where a reader disagreed or a rule failed (crops viewed)
report['visual']={'p027 39':'print 39 (Kraken read 30, Tess missed)','p027 154':'print 154','p316 469':'print 469 (both readers 460; old-style 9 descender)',
 'p034 2362':'print 2362 (Kraken 2302; 6 has ascender; ascending rule agrees)','p230 4529':'print 4529','p230 5565':'print 5565','p314 493':'print 493',
 'p028 438':'printed out of order (… 430 § 3 after 438); kept as printed'}
json.dump(report,open('logs/numcheck.json','w'),indent=1,ensure_ascii=False)
with open('logs/numcheck.txt','w') as f:
    f.write(f"TOTAL {dict(tot)}\n")
    for p,v in report['pages'].items(): f.write(f"p{p:03d} {v}\n")
    for fl in report['flagged']:
        if len(fl['why'])>1 or any(w.startswith('rule') for w in fl['why']):
            f.write(f"p{fl['page']:03d} {fl['n']} [{fl['role']}] {'; '.join(fl['why'])} | {fl['ctx']}\n")
#print(open('logs/numcheck.txt').read())
