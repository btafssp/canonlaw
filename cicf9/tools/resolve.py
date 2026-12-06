"""raw page records -> resolved entries {batch}/pNNN.json + logs/{batch}-numcheck-KIND.tsv
Shared by b1_resolve.py and b2_resolve.py, which differ only in batch name and starting canon number."""
import json, re, sys
from b1_parse import parse_refs_tess, kr_candidates, choose_kr, ok_list, fmt_refs, NUMFIX
from paths import WORK as W
CAN=re.compile(r'\s*[-—–]?\s*[cC]?an\.?\s*',)
def split_can(t):
    # refs start at the first 'dash can.'; if what follows is 'N - can.' (a council/Trent canon number in the label,
    # e.g. 'N. 7 – can. 3 - can. 132'), the refs start at the second one. Labels like 'sess. VII, ..., can. 1 — can. 731'
    # have an inner 'can.' with no dash, which is skipped.
    ms=list(re.finditer(r'[-—–¬]\s*[cC]?an\.\s*',t))
    if ms:
        m=ms[0]
        if len(ms)>1 and re.match(r'\d+\s*$',t[m.end():ms[1].start()]): m=ms[1]
    else:
        m=re.search(r'[-—–]?\s*\b[cC]?an\.\s*',t)
        # 'sess. XXIV, de matrimonio, can.9—' / '..., can.' (number on next line): inner canon number, not refs
        if m and re.match(r'\d{0,2}\s*[-—–¬]?\s*$',t[m.end():]): m=None
    return (t[:m.start()],t[m.end():]) if m else (t,None)
def norm_label(s):
    s=s.strip(' -—–')
    s=re.sub(r'^caun\.\s*','c. un. ',s)
    s=re.sub(r'^C\s+(?=\d)','c. ',s)
    s=re.sub(r'^[Cce]\s*[.,]\s*','c. ',s)
    s=re.sub(r'^N\s*[.,]\s*','N. ',s)
    s=re.sub(r'(c\. [\dIlio]+)[.]\s',r'\1, ',s)  # 'c. 7. D.' -> 'c. 7, D.'
    s=re.sub(r'(?<=c\. )([\dIlioO]+)',lambda m:m[1].translate(NUMFIX),s)
    s=re.sub(r'(?<=N\. )([\dIlioO]+)',lambda m:m[1].translate(NUMFIX),s)
    s=re.sub(r'\s+',' ',s).replace(' ,',',')
    return s
def digits(s): return re.findall(r'\d+',s.translate(NUMFIX))
def resolve(batch, kind, pages, col0, lastN=None):
    log=[]; stats=dict(numbers=0,agree=0,corrected=0,flagged=0,unconfirmed=0)
    state=dict(lastN=lastN,lastkey=None,lastc=0)
    col=col0-1
    for p in pages:
        raw=json.load(open(f'{W}/{batch}/p{p:03d}.raw.json'))
        ents=[]; cur=None
        for r in raw['recs']:
            if r['t']=='col':
                col+=1; ents.append(dict(t='col',n=col)); cur=None; continue
            if r['t']=='cont' and cur is not None:
                cur['kr']+=' '+r['text']; cur['ts']+=' '+r['tess']; cur['boxes'].append(r['box']); continue
            if r['t']=='cont' and ents and ents[-1]['t'] in('h','note'):
                ents[-1]['text']+=' '+r['text']; continue
            if r['t'] in ('h','note') and cur is not None and split_can(cur['kr'])[1] is None and re.search(r'([,¬-]|\bcan\.|,\s*X)\s*$',cur['kr']):
                cur['kr']+=' '+r['text']; cur['ts']+=' '+r['tess']; cur['boxes'].append(r['box']); continue   # wrapped label line
            if r['t'] in ('h','note'):
                if r['t']=='note' and ents and ents[-1]['t']=='note' and not re.match(r'^\W*\d',r['text']):
                    ents[-1]['text']+=' '+r['text']; continue
                ents.append(dict(t=r['t'],text=r['text'],col=col)); cur=None; continue
            cur=dict(t='entry',kr=r['text'],ts=r['tess'],boxes=[r['box']],col=col); ents.append(cur)
        for e in ents:
            if e['t']!='entry': continue
            e['p']=p; e['flags']=[]
            lab,refs=split_can(e['kr']); _,trefs=split_can(e['ts'].replace('Can.','can.').replace(' an.',' can.'))
            if trefs is None:
                m=re.search(r'[-—–]\s*c?an\.?',e['ts']); trefs=e['ts'][m.end():] if m else None
            e['label']=norm_label(lab)
            # label number check (c. n / N. n)
            m=re.match(r'(c|N)\. (\d+)',e['label']); 
            if m:
                stats['numbers']+=1; n=int(m[2]); td=digits(e['ts'][:12])
                if td and int(td[0])==n: stats['agree']+=1
                elif m[1]=='N' and state['lastN'] is not None and n!=state['lastN']+1 and td and int(td[0])==state['lastN']+1:
                    e['label']=e['label'].replace(f'N. {n}',f'N. {td[0]}',1); stats['corrected']+=1; log.append((p,e['col'],'label',n,td[0],'corrected (sequence)')); n=int(td[0])
                elif m[1]=='N' and state['lastN'] is not None and n==state['lastN']+1: stats['agree']+=1
                elif not td: stats['unconfirmed']+=1
                else:
                    e['flags'].append(dict(what='label',kr=str(n),ts=td[0] if td else '')); stats['flagged']+=1; log.append((p,e['col'],'label',n,td[0] if td else '','FLAG'))
                if m[1]=='N':
                    if state['lastN'] is not None and n!=state['lastN']+1:
                        e.setdefault('misprint',[]).append(dict(printed=f'N. {n}',likely=f'N. {state["lastN"]+1}',why='N. sequence'))
                    state['lastN']=n
            if refs is None:
                # C-type entry or label-only: compare digit sequences
                kd=re.findall(r'\d+',e['label']); tdd=digits(e['ts'])
                # Roman numerals (I, II, III) are read as 1/11/111 by Tesseract digits-only: drop all-1 tokens Kraken lacks
                tdd=[t for t in tdd if not (set(t)=={'1'} and t not in kd)]
                stats['numbers']+=len(kd)
                if kd==tdd or not kd: stats['agree']+=len(kd)
                else:
                    from collections import Counter
                    if sorted(kd)==sorted(tdd): stats['agree']+=len(kd)
                    elif not [t for t in (Counter(tdd)-Counter(kd)).elements() if set(t)!={'1'}] and len(kd)>=1:  # Tesseract only dropped numbers; no conflict
                        stats['agree']+=len(tdd); stats['unconfirmed']+=len(kd)-len(tdd)
                    else:
                        e['flags'].append(dict(what='text',kr=' '.join(kd),ts=' '.join(tdd))); stats['flagged']+=1
                        log.append((p,e['col'],'text',' '.join(kd),' '.join(tdd),'FLAG'))
                continue
            kl=choose_kr(kr_candidates(refs)); tl=parse_refs_tess(trefs) if trefs else None
            n_items=len(kl); stats['numbers']+=sum(1+len(x[1]) if x else 1 for x in kl)
            okk=ok_list(kl); okt=tl is not None and ok_list(tl)
            if tl is not None and kl==tl:
                e['refs']=tl; stats['agree']+=sum(1+len(x[1]) for x in tl)
            elif okt and not okk:
                e['refs']=tl; stats['corrected']+=1; log.append((p,e['col'],'refs',refs,trefs,'corrected: Tesseract reading passes rules'))
            elif okk and tl is not None and len(tl)==len(kl):
                # both readable; positions that differ are flagged
                e['refs']=kl; diffs=[i for i,(a,b) in enumerate(zip(kl,tl)) if a!=b]
                if okt:
                    e['flags'].append(dict(what='refs',kr=fmt_refs(kl),ts=fmt_refs(tl),items=diffs)); stats['flagged']+=1
                    log.append((p,e['col'],'refs',fmt_refs(kl),fmt_refs(tl),'FLAG'))
                else:
                    stats['corrected']+=0; stats['agree']+=1; log.append((p,e['col'],'refs',fmt_refs(kl),trefs,'kept Kraken: Tesseract fails rules'))
            elif okk:
                e['refs']=kl; log.append((p,e['col'],'refs',fmt_refs(kl),trefs,'kept Kraken: Tesseract unparsable'))
                if tl is None and trefs and len(digits(trefs))<len(digits(fmt_refs(kl)))-2:
                    e['flags'].append(dict(what='refs',kr=fmt_refs(kl),ts=trefs.strip())); stats['flagged']+=1
            else:
                e['refs']=kl if all(kl) else None; e['rawrefs']=refs
                both_agree_fail = tl is not None and kl==tl
                e['flags'].append(dict(what='refs',kr=refs.strip(),ts=(trefs or '').strip())); stats['flagged']+=1
                log.append((p,e['col'],'refs',refs,trefs,'FLAG: neither passes rules'))
        json.dump(dict(p=p,header=raw['header_nums'],ents=ents),open(f'{W}/{batch}/p{p:03d}.json','w'),ensure_ascii=False,indent=0)
    return log,stats
def main(batch, lastN=None, argv=None):
    argv=sys.argv[1:] if argv is None else argv
    kind=argv[0]; col0=int(argv[1]); pages=list(map(int,argv[2:]))
    log,st=resolve(batch,kind,pages,col0,lastN)
    with open(f'{W}/logs/{batch}-numcheck-{kind}.tsv','w') as f:
        f.write('page\tcol\tfield\tkraken\ttesseract\tverdict\n')
        for r in log: f.write('\t'.join(map(str,r))+'\n')
    print(kind,st)
