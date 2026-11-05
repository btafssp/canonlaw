"""CICF IX batch 1 builder (reflowed edition from the eye-checked sources).
src-b1/TOC.txt (Gallica pp. 9-19), src-b1/B.txt (cols 13-140), src-b1/C.txt (cols 329-404)
usage: build_b1.py OUT.pdf [--only SPEC ...]   SPEC = TOC | B[:c0-c1,c0-c1...] | C[:...]   (default: everything)"""
import re, sys, html, pathlib
W=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(W/'tools')); import corrig
EMR=corrig.load()
def esc(s): return html.escape(s,quote=False)
def vi(s): return re.sub(r'VI[°ºo](?![a-z])','VI<span class="ord">o</span>',s)     # item 10: ordinal indicator at render
class Doc:
    def __init__(s): s.fn={}; s.out=[]
def inl(t,col,doc):
    t=re.sub(r' (§|–) ',lambda m:'\u00a0'+m[1]+' ' if m[1]=='§' else ' –\u00a0',t)
    t=re.sub(r'§ ','§\u00a0',t)
    t=corrig.apply(esc(t),col,EMR)
    def f(m):
        n=m[1]; txt=doc.fn[(n,doc.i)]
        return f'<span class="fn" data-n="{n}">{vi(esc(txt))}</span>'
    return vi(re.sub(r'\^(\d)',f,t))
DE=re.compile(r'(?<=, )((?:definitio )?de .+?)(?=(?:,? (?:c\.|can\.|C\.)| \(\?\)|, prooemium)|,?$)')
def ital(lab):        # scan convention: title phrases "de ..." (Trent/Vatican sess., Actio, de poenit., de cons.) are italic
    return DE.sub(lambda m:'<i>'+m[1]+'</i>',lab)
def boldname(t):      # scan convention (Tab. C): in numbered mixed-case headings only the name is bold
    m=re.match(r'^(\S+ –[ \u00a0])(.*?)((?: \((?:[^()]|\([^()]*\))*\))?)$',t)
    if not m: return t
    d=' <span class="nw">'+m[3][1:]+'</span>' if m[3] else ''
    if re.search('[a-z]',re.sub(r'<span.*','',m[2])): return m[1]+'<b>'+m[2]+'</b>'+d
    return m[1]+m[2]+d
    return t
def heading(t,kind,first):
    m=re.match(r'^(\S+) – (.*)$',t)
    num=re.sub(r'\^\d','',m[1]) if m else ''
    if first: return 'tabtitle'
    if re.fullmatch(r'[IVX]+',num): return 'h-sec'
    if re.fullmatch(r'[a-z]\.?|[α-ω]',num) or num in('a-','b-','c-'): return 'h-sub'
    if re.fullmatch(r'\d+',num): return 'h-num'
    return 'h-plain'
def table(kind,sel):
    L=(W/f'src-b1/{kind}.txt').read_text().split('\n')
    doc=Doc(); col=None; out=[]; first=True; pend_cm=None
    # collect footnotes first (FN lines follow their marks)
    for i,l in enumerate(L):           # each ^n mark takes the next FN n line after it
        for n in re.findall(r'\^(\d)',l):
            j=min((j for j in range(len(L)) if L[j].startswith(f'FN {n} ')),key=lambda j:abs(j-i))   # nearest FN n line
            doc.fn[(n,i)]=L[j][5:]
    def on(c): return sel is None or (c is not None and any(a<=c<=b for a,b in sel))
    last=None
    for doc.i,l in enumerate(L):
        if l.startswith('@p') or not l.strip() or l.startswith('FN '): continue
        if l.startswith('@col '):
            col=int(l[5:])
            if on(col):
                if last is not None and col!=last+1: out.append(f'<p class="gapnote">[test extract: cols. {last+1}–{col-1} omitted]</p>')
                last=col; out.append(f'<div class="cm">col. {col}</div>')
            continue
        if not on(col): 
            if l.startswith(('H','HH')) and first: first=False
            continue
        tag,_,rest=l.partition(' ')
        if tag in('H','HH'):
            cls=heading(rest,kind,first); first=False
            if cls=='tabtitle':
                t=inl(rest,col,doc)
                t=re.sub(r'^([BC]) – TABELLA ',r'\1 – TABELLA<br>',t)
                cm=out.pop() if out and out[-1].startswith('<div class="cm">') else ''
                out.append(f'<h1 class="tabtitle">{t}</h1><div class="shortrule"></div>'+cm)
            else:
                span=' span' if tag=='HH' or cls=='h-sec' else ''
                h=inl(rest,col,doc)
                if cls=='h-num': h=boldname(h)
                out.append(f'<h2 class="{cls}{span}">{h}</h2>')
        elif tag in('E','E2'):
            lab,_,refs=rest.partition(' | ')
            R=inl(refs,col,doc); a,sp,b=R.partition(' ')
            s=ital(inl(lab,col,doc))+(f' <span class="nw">–\u00a0can.\u00a0{a}</span>{sp}{b}' if refs else '')
            out.append(f'<p class="{"e2" if tag=="E2" else "e"}">{s}</p>')
        elif tag=='T':
            out.append(f'<p class="{"v" if rest.startswith("Vide") else "t"}">{inl(rest,col,doc)}</p>')
        else: raise SystemExit(f'unknown line: {l}')
    L_,R_={'B':('Tabella B','C. I. C. fontes canonibus comparati'),'C':('Tabella C','C. I. C. fontium Auctores')}[kind]
    def isH(x): return x.startswith(('<h1','<h2'))
    def isSpan(x): return x.startswith('<h1') or (x.startswith('<h2') and ' span"' in x)
    def isE(x): return x.startswith('<p class="e') or x.startswith('<p class="v') or x.startswith('<p class="t')
    # group each run of headings with its first two entries (column markers ride along)
    G=[]; i=0
    while i<len(out):
        if isH(out[i]) and not isSpan(out[i]):
            g=[]; 
            while i<len(out) and isH(out[i]) and not isSpan(out[i]): g.append(out[i]); i+=1
            n=0; tot=0      # n: entries since the last heading in the chain
            while i<len(out) and not isSpan(out[i]):
                if isH(out[i]):
                    if tot>=2 and n>=1: break          # previous section complete and >=2 lines kept
                    n=0
                elif n>=2: break
                g.append(out[i]); e=isE(out[i]); n+=e; tot+=e; i+=1
            G.append('<div class="keep">'+''.join(g)+'</div>')
        else: G.append(out[i]); i+=1
    # split multicol at spanning headings; a spanning heading is kept with the start of the following columns
    html_=[]; buf=[]; span=[]
    def flush():
        if buf or span:
            html_.append('<div class="blk">'+''.join(span)+('<div class="mc">'+'\n'.join(buf)+'</div>' if buf else '')+'</div>')
        buf.clear(); span.clear()
    for x in G:
        if isSpan(x):
            if buf: flush()
            span.append(x)
        else: buf.append(x)
    flush()
    return f'<section class="tab sec-{kind}" style="string-set: rhl \'{L_}\', rhr \'{R_}\'">'+'\n'.join(html_)+'</section>'
def prol():
    out=['<section class="prol" style="string-set: rhl \'Prolegomena\', rhr \'Prolegomena\'">']; last=None
    def inl(x): return re.sub(r'\*([^*]+)\*',r'<i>\1</i>',esc(x)).replace(' — ','&#8201;—&#8201;')
    for l in (W/'src-b1/PROL.txt').read_text().splitlines():
        tag,_,x=l.partition(' ')
        if tag=='H': out.append('<h1 class="prolttl">'+'<br>'.join(x.split('|'))+'</h1><div class="shortrule"></div>')
        elif tag in('P','P~'):
            # a paragraph that did not end with . or : at a page break continues
            if last is not None and not re.search(r'[.:]$',out[last][:-4]):
                out[last]=out[last][:-4]+('' if tag=='P~' else ' ')+inl(x)+'</p>'
            else: out.append('<p>'+inl(x)+'</p>'); last=len(out)-1
            if tag=='P~': pass
        elif tag=='S': out.append(f'<p class="sig">{esc(x)}</p>')
        elif tag=='@p': pass
    return '\n'.join(out)+'</section>'
def toc():
    L=(W/'src-b1/TOC.txt').read_text().split('\n'); out=['<section class="toc" style="string-set: rhl \'Index Tabellarum\', rhr \'Index Tabellarum\'">']
    for l in L:
        if l.startswith('@p') or not l.strip(): continue
        lab,_,cols=l.partition('|'); lab=vi(esc(lab)); cols=esc(cols)
        if lab.startswith('PROLEGOMENA'): out.append('<p class="t0 hd"><span class="pg">PAG.</span>&#160;</p><p class="t0 sc">Prolegomena ad Codicis Iuris Canonici Fontium Tabellas<span class="pg">v</span></p><p class="t0 hd"><span class="pg">COL.</span>&#160;</p>'); continue
        lab=re.sub(r'^([A-H]\.)( – )',r'<i>\1</i>\2',lab)
        lab=re.sub(r'^([a-z]\.)( – )',r'<i>\1</i>\2',lab).replace('Urbis et Orbis','<i>Urbis et Orbis</i>').replace('Nullius','<i>Nullius</i>')   # Index Tabellarum italics as printed (Gallica pp. 19, 22)
        if lab=='INDEX TABELLARUM': out.append('<h1 class="tocttl">INDEX TABELLARUM</h1><div class="shortrule"></div>'); continue
        if re.match(r'^<i>[A-H]\.</i> – ',lab) or lab.isupper(): lv='t0'
        elif re.match(r'^[IVXL]+\. – ',lab): lv='t1'
        elif re.match(r'^\d+\. – ',lab): lv='t1b'
        elif re.match(r'^\d+\. ',lab): lv='t2'
        elif re.match(r'^(<i>)?[a-z]\.(</i>)? – ',lab): lv='t3'
        elif re.match(r'^[α-ω]\. ',lab): lv='t4'
        else: lv='t3'
        out.append(f'<p class="{lv}{"" if cols else " nc"}">{lab}<span class="pg">{cols}</span></p>')
    return '\n'.join(out)+'</section>'
CSS=r'''
@page{size:170mm 250mm;margin:16mm 14mm 17mm 16mm;
 @top-center{font:italic 9pt EBG;color:#333}
 @bottom-center{content:counter(page);font:9pt EBG}
 @footnote{border-top:.5pt solid #555;padding-top:1.5mm;margin-top:3mm}}
@page:left{@top-center{content:string(rhl)}}
@page:right{@top-center{content:string(rhr)}}
html{font-feature-settings:"locl" 0;font-family:EBG;font-size:9.6pt;line-height:1.3;color:#111;hyphens:none;font-kerning:normal}
section{break-before:page}
.shortrule{width:16mm;border-top:.6pt solid #111;margin:2.5mm auto 5mm;column-span:all}
.tabtitle,.tocttl{font-weight:400;text-align:center;font-size:12pt;letter-spacing:.06em;line-height:1.4;margin:0 0 1mm;column-span:all}
.tab .mc{columns:2;column-gap:9mm;column-rule:.4pt solid #555;column-fill:balance}
.tab{columns:auto}
p{orphans:2;widows:2}
.keep{break-inside:avoid}
.ord{font-size:.6em;vertical-align:.6em;line-height:0;letter-spacing:0}
.v{margin:0 0 .35mm;padding-left:1.8em;text-indent:-1.8em;text-align:left}
.blk > h1, .blk > h2{break-after:avoid}
h2{font-weight:400;text-align:center;break-after:avoid;margin:3mm 0 1.6mm;font-size:9.8pt;line-height:1.3;letter-spacing:.03em}
h2.span{column-span:all;font-size:10.8pt;margin:4mm 0 3mm}
h2.h-sub{letter-spacing:.06em}
h2.h-plain{font-size:9pt;letter-spacing:.08em}
.cm{font-size:9.6pt;font-weight:700;color:#8a1016;text-align:right;margin:.6mm 0 .4mm;break-after:avoid;letter-spacing:.02em}
.e{margin:0 0 .35mm;padding-left:1.8em;text-indent:-1.8em;text-align:left}
.e2{margin:0 0 .35mm;padding-left:3.2em;text-indent:-1.8em}
.nw{white-space:nowrap}
.gapnote{font-size:8pt;font-style:italic;color:#666;text-align:center;margin:2mm 0}
.t{margin:.6mm 0 .4mm;text-align:center}
.fn{float:footnote;font-size:8pt;line-height:1.3;text-align:justify;text-indent:0;padding-left:0;margin:0;white-space:normal;font-weight:400;letter-spacing:0;text-transform:none}
.fn::footnote-call{content:"(" attr(data-n) ")";font-size:.65em;vertical-align:.55em}
.fn::footnote-marker{content:"(" attr(data-n) ") "}
.toc{columns:2;column-gap:6mm;column-rule:.4pt solid #555}
.toc p{margin:0 0 .2mm;font-size:8.6pt;line-height:1.2}
.toc p{padding-right:2.7em;position:relative}
.toc p::after{content:leader('. ')}
.toc p .pg{position:absolute;right:0;bottom:0;text-indent:0}
.toc p.nc::after{content:none}
.toc .t0{text-align:left;margin:2.5mm 0 1mm;padding-left:2em;text-indent:-2em;letter-spacing:.02em}
.toc .t1{padding-left:2em;text-indent:-1.4em;margin-top:.8mm}
.toc .t1b{padding-left:3.5em;text-indent:-1.4em}
.toc .t2{padding-left:4em;text-indent:-1.4em}
.toc .t3{padding-left:5.5em;text-indent:-1.4em}
.toc .t4{padding-left:7em;text-indent:-1.4em}
h2 b{font-weight:700}
.toc p.sc{font-variant:small-caps;font-feature-settings:"locl" 0,"smcp" 1}
.toc p.hd{font-size:6.5pt;margin:1.5mm 0 0;letter-spacing:.08em}
.toc p.hd::after{content:none}
.prol{page:prol}.toc{page:toc}
.tab.sec-B{page:tabB}
@page :first{counter-reset:page 5}
@page :nth(1 of tabB){counter-reset:page 1}
@page :nth(1 of prol){@top-right{content:none}@top-center{content:none}}
@page :nth(1 of toc){@top-right{content:none}@top-center{content:none}}
@page prol,toc{@bottom-center{content:none}@top-center{vertical-align:bottom}}
@page prol:left,toc:left{@top-left{content:counter(page,upper-roman);font:8pt EBG;letter-spacing:.05em;vertical-align:bottom}}
@page prol:right,toc:right{@top-right{content:counter(page,upper-roman);font:8pt EBG;letter-spacing:.05em;vertical-align:bottom}}
@page :first{@top-center{content:none}@top-right{content:none}}
.prol p{text-align:justify;text-indent:1.6em;margin:0;font-size:12.4pt;line-height:1.5;hyphens:manual}
.prol p.sig{text-align:right;text-indent:0;margin-top:5mm;letter-spacing:.12em;padding-right:8mm}
.prolttl{font-weight:400;text-align:center;font-size:13pt;letter-spacing:.06em;line-height:1.45;margin:22mm 0 1mm}
div.corrig{break-before:auto;margin-top:8mm;break-inside:avoid}
'''
FONTS=''.join(f'@font-face{{font-family:EBG;src:url({W}/fonts/EBGaramond-{n}.ttf);font-weight:{w};font-style:{s}}}' for n,w,s in(('Regular',400,'normal'),('Italic',400,'italic'),('Bold',700,'normal'),('SemiBold',600,'normal')))
if __name__=='__main__':
    outpdf=sys.argv[1]; specs=sys.argv[3:] if len(sys.argv)>2 and sys.argv[2]=='--only' else ['PROL','TOC','B','C']
    body=[]; cols=set()
    for sp in specs:
        if sp=='TOC': body.append(toc()); continue
        if sp=='PROL': body.append(prol()); continue
        k,_,r=sp.partition(':'); sel=[tuple(map(int,x.split('-'))) for x in r.split(',')] if r else None
        body.append(table(k,sel))
        for a,b in sel or [(13,140) if k=='B' else (329,404)]: cols|=set(range(a,b+1))
    body.append(corrig.corrigenda(EMR,cols).replace("string-set: rh 'CORRIGENDA'","string-set: rhl 'Corrigenda', rhr 'Corrigenda'").replace('<section class="corrig"','<div class="corrig"').replace('</section>','</div>'))
    doc=f'<!doctype html><html lang="la"><head><meta charset="utf-8"><style>{FONTS}{corrig.CSS.split(".prov")[0]}{CSS}</style></head><body>{"".join(body)}</body></html>'
    from weasyprint import HTML
    HTML(string=doc,base_url=str(W)).write_pdf(outpdf); print('wrote',outpdf)
