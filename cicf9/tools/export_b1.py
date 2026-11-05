"""Batch 1 exports from src-b1/{B,C,TOC}.txt + logs/emendations.tsv (matches build_b1.py PDF text).
Run: ~/.venvs/kraken/bin/python tools/export_b1.py"""
import re,pathlib,difflib,sys
W=pathlib.Path(__file__).resolve().parent.parent; X=W/'export'
sys.path.insert(0,str(W/'tools')); import corrig
EM=corrig.load()
def clean(s): return re.sub(r'VI[°ºo](?![a-z])','VIº',re.sub(r'\^\d+','',s)).strip()
def emend(s,col):
    for r in EM:
        if r['col']==col and r['printed'] in s and not r.get('used'):
            r['used']=1; return s.replace(r['printed'],r['corrected'],1),'printed '+r['printed']
    return s,''
def table(k):
    col=p=0; head=''; txt=[]; tsv=[]
    for l in (W/f'src-b1/{k}.txt').read_text().splitlines():
        tag,_,t=l.partition(' ')
        if tag=='@p': p=int(t)
        elif tag=='@col': col=int(t); txt.append(f'[col. {col}]')
        elif tag in('H','HH'): head=clean(t); txt.append(head)
        elif tag=='T': txt.append(clean(t))
        elif tag in('E','E2'):
            src,_,can=t.partition(' | '); src,can=clean(src),clean(can)
            src,n1=emend(src,col); can,n2=emend(can,col); note=n1 or n2
            tsv.append([col,p,head,src,can,'',note])
            txt.append(src+(f' – can. {can}' if can else '')+(f'   [{note}]' if note else ''))
    return txt,tsv
res={}
for k,name in [('B','tabella-B-13-140'),('C','tabella-C-329-404')]:
    txt,tsv=table(k); res[name]=tsv
    (X/f'{name}.txt').write_text('\n'.join(txt)+'\n')
    (X/f'{name}.tsv').write_text('col\timage\theading\tsource\tcanons\tprovisional\tnote\n'+''.join('\t'.join(map(str,r))+'\n' for r in tsv))
toc=[]
for l in (W/'src-b1/TOC.txt').read_text().splitlines():
    if l.startswith('@'): continue
    lab,_,pg=l.partition('|'); lab=clean(lab); toc.append(lab+(f'  ....  {pg.strip()}' if pg.strip() else ''))
(X/'index-tabellarum.txt').write_text('\n'.join(toc)+'\n')
# diff
ch=['col\told source\told canons\tnew source\tnew canons']; tot=0
for name,new in res.items():
    old=[l.split('\t') for l in (X/f'old-2026-11-04-1249/{name}.tsv').read_text().splitlines()[1:]]
    a=[(r[0],r[3],r[4]) for r in old]; b=[(str(r[0]),r[3],r[4]) for r in new]
    n=0
    for op,i1,i2,j1,j2 in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if op=='equal': continue
        for m in range(max(i2-i1,j2-j1)):
            o=a[i1+m] if i1+m<i2 else ('','',''); w=b[j1+m] if j1+m<j2 else ('','','')
            ch.append('\t'.join([w[0] or o[0],o[1],o[2],w[1],w[2]])); n+=1
    print(name,'old rows',len(a),'new rows',len(b),'changed',n); tot+=n
(X/'changes-since-1249.tsv').write_text('\n'.join(ch)+'\n'); print('total',tot)
