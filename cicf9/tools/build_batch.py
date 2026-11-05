"""Reusable batch builder: b1/pNNN.json (resolved) + logs/fixes.tsv (visual decisions) + logs/emendations.tsv
-> PDF, plus export/tabella-X-a-b.txt and .tsv.
usage: build_batch.py out.pdf  SECTION:first_col:last_col:p1-p2 ...   e.g. B:13:140:33-96 C:329:404:191-228"""
import json, re, sys, html, pathlib
W=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(W/'tools')); import corrig
from b1_parse import fmt_refs
EMR=corrig.load()
FIX={}; FIXL={}
fx=W/'logs/fixes.tsv'
if fx.exists():
    for l in fx.read_text().splitlines()[1:]:
        if l.strip():
            p,col,kr,final,*rest=l.split('\t')
            if rest and rest[0]: FIXL[(int(p),int(col),kr,rest[0])]=final   # optional 5th column: label, for keys shared by several entries
            else: FIX[(int(p),int(col),kr)]=final
NAMES={'B':'TABELLA B','C':'TABELLA C'}
TITLES={'B':'B – TABELLA FONTIUM|QUAE IN CODICIS CANONIBUS ALLEGANTUR','C':'C – TABELLA AUCTORUM SEU LEGISLATORUM|FONTIUM CODICIS IURIS CANONICI'}
def esc(s): return html.escape(s,quote=False)
def pilot_pages(kind,p0,p1):
    return [p for p in range(p0,p1+1) if (W/f'src/p{p:03d}.txt').exists() and not (W/f'b1/p{p:03d}.json').exists()]
stats=dict(entries=0,flag_open=0,fixed=0)
def entry_text(e):
    """returns (label, refs_text, provisional:bool, flagkey)"""
    lab=e['label']
    if 'refs' in e and e['refs']: refs=fmt_refs(e['refs'])
    else: refs=e.get('rawrefs','').strip() if 'rawrefs' in e else None
    prov=False; key=None
    if e['flags']:
        f=e['flags'][0]; key=(e['p'],e['col'],f['kr'])
        final=FIXL.get(key+(lab,),FIX.get(key))
        if final is not None:
            stats['fixed']+=1
            if f['what']=='label': lab=re.sub(r'\d+',final,lab,1)
            elif f['what']=='refs': refs=final
            else: lab=final
        else: prov=True; stats['flag_open']+=1
    return lab,refs,prov,key
def section(kind,c0,c1,pages,txt,tsv):
    out=[f'<section class="sec sec-{kind}" style="string-set: rh \'{NAMES[kind]}\'">']
    tblopen=False
    def close():
        nonlocal tblopen
        if tblopen: out.append('</tbody></table>'); tblopen=False
    pending=''; col=None; head=''
    if c0>{'B':13,'C':329}[kind] or True:
        pass
    for p in pages:
        d=json.load(open(W/f'b1/p{p:03d}.json'))
        for e in d['ents']:
            if e['t']=='col':
                col=e['n']; pending+=f'<span class="cm">col. {col}</span>'; txt.append(f'[col. {col}]'); continue
            if e['t'] in('h','note'):
                t=e['text']
                if kind in 'BC' and re.match(r'^[BC]\s*[-–—]\s*TABELLA',t): continue
                if re.search(r'^\W*\d*\s*[-–—]\s*Vol\.\s*IX\.?\s*$',t) or 'BIBLIOTH' in t or re.search(r'FACUL|CANGN|CANONIQ|DROIT C|BIBLIOT|CATHOL|INST[IH]T|PA[RE]IS',t): continue   # printer's signature / library stamp
                close(); t2=corrig.apply(esc(t),col,EMR)
                if e['t']=='h':
                    out.append(f'<h3>{pending}{t2}</h3>'); txt.append(t)
                    if (re.search(r'[A-Z]{4,}',t) and not re.fullmatch(r'[IVX\s]+',t)) or (kind=='C' and re.match(r'^(X\s*\(|D\.\s)',t)): head=t   # only real headings set the heading column
                else:
                    out.append(f'<p class="note">{pending}{t2}</p>'); txt.append('  NOTE: '+t)
                pending=''; continue
            stats['entries']+=1
            lab,refs,prov,key=entry_text(e)
            L=corrig.apply(esc(lab),col,EMR); R=corrig.apply(esc(refs),col,EMR) if refs else None
            if prov:
                if e['flags'][0]['what']=='refs' and R: R=f'<span class="prov">{R}</span>'
                else: L=f'<span class="prov">{L}</span>'
            flag='?' if prov else ''
            if R is not None and kind=='B':
                m=re.match(r'(c\. [^,]+|N\. \d+),?\s*(.*)',L)
                c,dd=(m[1],m[2]) if m else (L,'')
                if not tblopen: out.append('<table class="tb"><tbody>'); tblopen=True
                out.append(f'<tr><td class="c{" long" if len(c)>28 else ""}">{pending}{c}{"," if dd else ""}</td><td class="d">{dd}</td><td class="refs"><span class="dash">–</span> can. {R}</td></tr>')
                txt.append(f'{lab} – can. {refs}'+(' [?]' if prov else '')); tsv.append([col,p,head,lab,refs,flag])
            else:
                close(); out.append(f'<p class="ent">{pending}{L}'+(f' – can. {R}' if R else '')+'</p>')
                txt.append(lab+(f' – can. {refs}' if refs else '')+(' [?]' if prov else '')); tsv.append([col,p,head,lab,refs or '',flag])
            pending=''
    close()
    out.append(f'<p class="editorial">[Columns {c0}–{c1} of {NAMES[kind].title()} in this batch. Numbers with a dotted red underline are provisional, awaiting an eye-check against the scan.]</p></section>')
    return '\n'.join(out)
if __name__=='__main__':
    outpdf=sys.argv[1]; body=[]; cols=set()
    TITLE=(W/'tools/title.html').read_text().replace('Clean-text edition (pilot)','Clean-text edition (batch)')
    body.append(TITLE)
    (W/'export').mkdir(exist_ok=True)
    for spec in sys.argv[2:]:
        k,c0,c1,pr=spec.split(':'); c0,c1=int(c0),int(c1); a,b=map(int,pr.split('-'))
        txt=[]; tsv=[]
        body.append(section(k,c0,c1,list(range(a,b+1)),txt,tsv)); cols|=set(range(c0,c1+1))
        (W/f'export/tabella-{k}-{c0}-{c1}.txt').write_text('\n'.join(txt)+'\n')
        with open(W/f'export/tabella-{k}-{c0}-{c1}.tsv','w') as f:
            f.write('col\timage\theading\tsource\tcanons\tprovisional\n')
            for r in tsv: f.write('\t'.join(map(str,r))+'\n')
    body.append(corrig.corrigenda(EMR,cols))
    CSS=corrig.CSS+(W/'tools/book.css').read_text().replace('FONTDIR',str(W/'fonts'))+corrig.CSS
    doc=f'<!doctype html><html lang="la"><head><meta charset="utf-8"><title>Codicis Iuris Canonici Fontes, vol. IX: Tabellae (clean text, batch)</title><style>{CSS}</style></head><body>{"".join(body)}</body></html>'
    (W/'build/batch.html').write_text(doc)
    from weasyprint import HTML
    HTML(string=doc,base_url=str(W)).write_pdf(outpdf); print('wrote',outpdf,stats)
