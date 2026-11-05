"""Batch 2 exports -> export/b2/ (text per tabella + TSV). Emendations from logs/emendations-b2.tsv applied (‡ marks) as in build_b2.py.
Run: ~/.venvs/kraken/bin/python tools/export_b2.py"""
import re,pathlib,csv
W=pathlib.Path(__file__).resolve().parent.parent; X=W/'export/b2'; X.mkdir(parents=True,exist_ok=True)
EM=[r for r in csv.DictReader(open(W/'logs/emendations-b2.tsv'),delimiter='\t')]
def clean(s): s=re.sub(r'\^\d+','',s); return re.sub(r'\s+',' ',re.sub(r'<[^>]+>','',re.sub(r'\[fn\d+\]','',re.sub(r'VI[°ºo](?![a-z])','VIº',s)))).strip()
def em(s,col):
    note=''
    for r in EM:
        k='‡'+r['printed']
        if str(col)==r['col'] and k in s: s=s.replace(k,r['corrected'],1); note='printed '+r['printed']
    return s.replace('‡',''),note
SRC={'A':['src/p027.txt','src/p028.txt','src/p029.txt','src/p030.txt','src-b2/A.txt'],
 'D':['src/p229.txt','src/p230.txt','src/p231.txt','src/p232.txt','src-b2/D.txt'],'E':['src-b2/E.txt'],
 'F':['src/p313.txt','src/p314.txt','src/p315.txt','src/p316.txt','src-b2/F.txt']}
NAME={'A':'tabella-A','B':'tabella-B-141-328','D':'tabella-D-405-501','E':'tabella-E-502-572','F':'index-F-573-620-tabella-G-621-622'}
def pilot(k):
    txt=[]; tsv=[]; col=0; H={}; place=''
    for f in SRC[k]:
        L=(W/f).read_text().splitlines(); fns={m[1]:m[2] for m in (re.match(r'#fn (\d+) (.*)',l) for l in L) if m}
        for l in L:
            if not l.strip(): continue
            if l.startswith('#fn '): txt.append('    [nota '+l[4:]+']'); continue
            tag,_,b=l.partition(' ') if l.startswith('#') else ('',None,l)
            b,note=em(b or '',col); b=clean(b)
            if tag=='#col': col=int(b); txt.append(f'[col. {col}]'); continue
            if tag in('#ix','#can','#tb','#gap'): continue
            if tag=='#tabtitle': b=b.replace('|',' '); H={}; txt.append(b); continue
            if tag in('#h2','#h3','#h4','#h5','#st','#sb'):
                lv=['#h2','#h3','#h4','#h5','#st','#sb'].index(tag); H={i:v for i,v in H.items() if i<lv}; H[lv]=b; place=''; txt.append(b); continue
            if tag=='#pl': place=b; txt.append('  '+b); continue
            txt.append(('    ' if tag in('#r','#n') else '')+b+(f'   [{note}]' if note else ''))
            if k in('D','E') and tag in('#r','#n'): tsv.append([col,' > '.join(H[i] for i in sorted(H)),place,b,note])
            if k=='F' and tag=='': tsv.append([col,b,note])
            if k=='A' and tag=='': tsv.append([col,' > '.join(H[i] for i in sorted(H)),b,note])
    return txt,tsv
HD={'A':'col\theading\tline\tnote','D':'col\theading\tplace/person\tsource\tnote','E':'col\theading\tperson\tsource\tnote','F':'col\tentry\tnote'}
for k in 'ADEF':
    txt,tsv=pilot(k)
    (X/f'{NAME[k]}.txt').write_text('\n'.join(txt)+'\n')
    (X/f'{NAME[k]}.tsv').write_text(HD[k]+'\n'+''.join('\t'.join(map(str,r))+'\n' for r in tsv)); print(k,len(txt),len(tsv))
# B (same tag format as batch 1)
col=p=0; head=''; txt=[]; tsv=[]
for l in (W/'src-b2/B.txt').read_text().splitlines():
    tag,_,t=l.partition(' ')
    if tag=='@p': p=int(t)
    elif tag=='@col': col=int(t); txt.append(f'[col. {col}]')
    elif tag in('H','HH'): head=clean(t); txt.append(head)
    elif tag=='T': txt.append(clean(t))
    elif tag in('E','E2'):
        src,_,can=t.partition(' | '); src,n1=em(src,col); can,n2=em(can,col); src,can=clean(src),clean(can); note=n1 or n2
        tsv.append([col,p,head,src,can,note]); txt.append(src+(f' – can. {can}' if can else '')+(f'   [{note}]' if note else ''))
(X/f'{NAME["B"]}.txt').write_text('\n'.join(txt)+'\n')
(X/f'{NAME["B"]}.tsv').write_text('col\timage\theading\tsource\tcanons\tnote\n'+''.join('\t'.join(map(str,r))+'\n' for r in tsv)); print('B',len(txt),len(tsv))
import shutil
for f in ('b2-autoresolved.tsv','emendations-b2.tsv'): shutil.copy(W/'logs'/f,X/f)
