"""One-time: b1/pNNN.json + logs/fixes.tsv -> editable markup src-b1/{B,C}.txt (then hand-corrected against the scan).
Line kinds:  @col N | @p N (scan image) | H text | E label | refs | FN n text | T text (title)   ; leading '?' = needs eye-check"""
import json,re,sys,pathlib
W=pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0,str(W/'tools'))
import build_batch as bb
from b1_parse import kr_candidates, choose_kr, ok_list, fmt_refs, parse_refs_tess
STAMP=re.compile(r'^\W*\d*\s*[-–—]\s*Vol\.\s*IX\.?\s*$|BIBLIOTH|FACUL|CANGN|CANONIQ|DROIT C|INST[IH]T|PA[RE]IS')
REFLIKE=re.compile(r'^[\s§SIl\d;,\.\)/(5f8y»i\-]+$')
def parse(s):
    s=s.strip(' .,-—–')
    p=parse_refs_tess(re.sub(r'(?<=\d)\s*[5S8$]\s*(?=\d)',' § ',s)) if s else None
    if p and ok_list(p): return fmt_refs(p)
    c=choose_kr(kr_candidates(s))
    if c and ok_list(c): return fmt_refs(c)
    return None
for kind,pages in (('B',range(33,97)),('C',range(191,229))):
    out=[]
    for p in pages:
        f=W/f'b1/p{p:03d}.json'
        if not f.exists(): continue
        out.append(f'@p {p}')
        for e in json.load(open(f))['ents']:
            if e['t']=='col': out.append(f'@col {e["n"]}'); continue
            if e['t'] in('h','note'):
                t=e['text'].strip()
                if STAMP.search(t): continue
                if REFLIKE.match(t) and out and out[-1].startswith(('E ','?E ')) and ' | ' in out[-1]:
                    r=parse(t); out[-1]=('?' if not out[-1].startswith('?') else '')+out[-1]+'; '+(r or t)+'  #cont'; continue
                out.append(('?H ' if e['t']=='note' else 'H ')+t); continue
            lab,refs,prov,key=bb.entry_text(e)
            if 'refs' in e and not e['refs'] and e.get('rawrefs') is None and refs is None: refs=None
            q=''
            if refs is not None and (not e.get('refs')) and key is None:
                r=parse(refs); q='' if r else '?'; refs=r or refs
            if prov: q='?'
            out.append(f'{q}E {lab}'+(f' | {refs}' if refs is not None else ''))
    (W/f'src-b1/{kind}.txt').write_text('\n'.join(out)+'\n')
    print(kind,len(out),sum(l.startswith('?') for l in out))
