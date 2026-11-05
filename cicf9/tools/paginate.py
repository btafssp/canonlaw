"""Column layout rule of the original (Gallica): every printed page carries one column pair,
odd column LEFT, even column RIGHT (2k-1 | 2k). Rebuild each table section page by page:
content after marker 2k-1 up to marker 2k fills the left column, the rest the right.
A spanning heading splits the page into bands; the band holding the even marker is split there,
bands with no marker are balanced over two columns. Repeated markers (Tab. D quadrants) print once."""
from bs4 import BeautifulSoup, NavigableString, Tag
import re, json, pathlib
TF=pathlib.Path(__file__).with_name('tight.json')
TIGHT={int(k):v for k,v in json.loads(TF.read_text()).items()} if TF.exists() else {}   # pages whose pair must be set tighter to stay on one page (fit_pairs.py)
def flat(node,out):
    for ch in node.children:
        if isinstance(ch,NavigableString):
            if ch.strip(): out.append(('x',str(ch)))
            continue
        c=ch.get('class',[])
        if 'cm' in c: out.append(('cm',int(re.search(r'\d+',ch.text)[0]))); continue
        if 'gcols' in c: out.append(('pre',str(ch)))   # already laid out (E 501/502, G 621/622)
        elif ch.name in('h1',) or (ch.name=='h2' and 'span' in c) or 'shortrule' in c or 'finis' in c: out.append(('span',str(ch)))
        elif ch.name=='div' and ('blk' in c or 'mc' in c or 'keep' in c): flat(ch,out)
        else: out.append(('x',str(ch)))
def section(html):
    soup=BeautifulSoup(html,'html.parser'); sec=soup.find('section')
    items=[]; flat(sec,items)
    pages=[]; cur=None; pend=[]
    def knum(t,v): return (v+1)//2 if t=='cm' else ((int(re.search(r'col\. (\d+)',v)[1])+1)//2 if t=='pre' and 'col.' in v else None)
    for t,v in items:
        k=knum(t,v)
        if k is not None and (cur is None or cur['k']!=k):
            cur={'k':k,'it':pend}; pages.append(cur); pend=[]   # headings standing just before a new page's first column open that page
        if t=='span' and cur is not None and k is None: pend.append((t,v)); continue
        if pend and cur is not None and cur['it'] is not pend: cur['it'].extend(pend); pend=[]   # headings followed by text stay on this page
        if cur is None: pend.append((t,v))
        else: cur['it'].append((t,v))
    if pend: pages[-1]['it'].extend(pend)
    outp=[]
    for pg in pages:
        # bands: a new band only where the column pair starts again lower on the page (Tab. D quadrants, Gallica p229)
        bands=[[]]; seen=set()
        for t,v in pg['it']:
            if t=='cm' and v in seen and v%2:
                mv=[]
                while bands[-1] and bands[-1][-1][0]=='span': mv.insert(0,bands[-1].pop())
                bands.append(mv)
            elif t=='span' and any(x[0]=='cm' and x[1]%2==0 for x in bands[-1]) and bands[-1][-1][0]!='span': bands.append([])   # heading below both column tops spans the page (Gallica p302)
            if t=='cm': seen.add(v)
            bands[-1].append((t,v))
        shown=set(); h=[]
        def cm(v):
            if v in shown: return ''
            shown.add(v); return f'<div class="cm{" cmL" if v%2 else ""}">col. {v}</div>'
        def col(x): return ''.join(cm(v) if t=='cm' else (v.replace(' span"','"') if t=='span' else v) for t,v in x)
        for b in bands:
            lead=[x for x in b[:next((j for j,x in enumerate(b) if x[0] not in('span','cm')),len(b))]]
            b=[x for x in lead if x[0]=='span']+[x for x in lead if x[0]=='cm']+b[len(lead):]   # a repeated column number before a spanning heading (Tab. D p229) goes below it
            i=0
            while i<len(b) and b[i][0]=='span': i+=1
            h.append(''.join(v for t,v in b[:i])); rest=b[i:]
            if any(t=='pre' for t,v in rest): h.append(''.join(v for t,v in rest)); continue
            ev=[j for j,(t,v) in enumerate(rest) if t=='cm' and v%2==0]
            if ev:
                if any('class="e ce"' in v for t,v in rest if t=='x'):   # Tab. A: each printed column is two sub-columns of canon numbers (Gallica p28)
                    def halves(x):
                        hd=[] ; body=list(x)
                        while body and body[0][0]!='x' : hd.append(body.pop(0))
                        while body and body[0][0]=='x' and 'class="e ce"' not in body[0][1]: hd.append(body.pop(0))
                        m=(len(body)+1)//2; return col(hd),col(body[:m]),col(body[m:])
                    a=halves(rest[:ev[0]]); b=halves(rest[ev[0]:])
                    h.append(f'<div class="pair"><div class="pl">{a[0]}<div class="sub2"><div>{a[1]}</div><div>{a[2]}</div></div></div><div class="pr">{b[0]}<div class="sub2"><div>{b[1]}</div><div>{b[2]}</div></div></div></div>')
                else: L=col(rest[:ev[0]]); R=col(rest[ev[0]:]); h.append(f'<div class="pair"><div class="pl">{L}</div><div class="pr">{R}</div></div>')
            elif rest: h.append('<div class="mc">'+col(rest)+'</div>')
        lv=TIGHT.get(pg['k'],0); outp.append(f'<div class="opg{f" t{lv}" if lv else ""}" style="string-set: cl \'{2*pg["k"]-1}\', cr \'{2*pg["k"]}\'">{"".join(h)}</div>')
    attrs=''.join(f' {a}="{v if isinstance(v,str) else " ".join(v)}"' for a,v in sec.attrs.items())
    return f'<section{attrs}>'+''.join(outp)+'</section>'
def apply(doc):
    return re.sub(r'<section class="tab sec-[A-G]".*?</section>',lambda m:section(m[0]),doc,flags=re.S)
CSS=('.opg{break-before:page}.opg:first-child{break-before:auto}'
     '.sub2{display:flex;gap:4mm}.sub2>div{flex:1 1 0}.pair{display:flex;align-items:flex-start}.pl,.pr{flex:1 1 0;min-width:0}.pl{padding-right:4.5mm}'
     ''.join(f'.opg.t{i}{{font-size:{100-5*i}%;line-height:{1.25-.03*i}}}.opg.t{i} p{{margin-bottom:{max(0,.35-.08*i):.2f}mm}}.opg.t{i} h2{{font-size:{9.8*(1-.05*i):.2f}pt;margin-top:{max(.8,3-.4*i):.1f}mm;margin-bottom:{max(.6,1.6-.2*i):.1f}mm}}' for i in range(1,10))+'.pr{padding-left:4.5mm;border-left:.4pt solid #555;align-self:stretch}.cmL{text-align:left}'
     '.tab .cm{display:none}'   # column numbers live in the page header (Gallica: 7 | Tabella A | 8)
     '@page{@top-center{vertical-align:bottom;padding-bottom:6mm}@top-left{padding-bottom:6mm}@top-right{padding-bottom:6mm}}@page{@top-center{vertical-align:bottom}@top-left{content:string(cl);font:10pt EBG;font-variant-numeric:lining-nums;vertical-align:bottom}@top-right{content:string(cr);font:10pt EBG;font-variant-numeric:lining-nums;vertical-align:bottom}}')
