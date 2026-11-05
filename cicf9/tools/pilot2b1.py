"""Convert proofread pilot source pages (src/pNNN.txt) to b1/pNNN.json so batches can include them."""
import json,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent)); from b1_parse import parse_refs_tess
W=pathlib.Path(__file__).resolve().parent.parent
for p in map(int,sys.argv[1:]):
    ents=[]
    for l in (W/f'src/p{p:03d}.txt').read_text().splitlines():
        if not l.strip() or l.startswith('#tb'): continue
        if l.startswith('#col'): col=int(l.split()[1]); ents.append(dict(t='col',n=col)); continue
        if l.startswith('#'): ents.append(dict(t='h',text=l.split(' ',1)[1].replace('|',' '),col=col)); continue
        parts=l.split('|'); lab=', '.join(parts[:-1]); r=parse_refs_tess(parts[-1])
        e=dict(t='entry',p=p,col=col,label=lab,flags=[])
        if r: e['refs']=r
        else: e['rawrefs']=parts[-1]
        ents.append(e)
    json.dump(dict(p=p,header=[],ents=ents,pilot=True),open(W/f'b1/p{p:03d}.json','w'),ensure_ascii=False)
