"""Build the clean-text edition (pilot) from src/pNNN.txt -> build/cicf9.html -> PDF."""
import re, sys, html, pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent)); import corrig
EMR=corrig.load()
W=pathlib.Path(__file__).resolve().parent.parent
PILOT=[1,2,3,4,5,6,27,28,29,30,33,34,229,230,231,232,313,314,315,316]
SECTIONS=[('prol',[3,4,5,6],'PROLEGOMENA'),('A',[27,28,29,30],'TABELLA A'),('B',[33,34],'TABELLA B'),
          ('D',[229,230,231,232],'TABELLA D'),('F',[313,314,315,316],'INDEX F')]
GAPS={'prol':'Prolegomena pp. IX–X and the Index Tabellarum (images 7–26) are not part of this pilot.',
      'A':'Columns 9–12 (end of Tabella A) are not part of this pilot.',
      'B':'Columns 17–404 (rest of Tabella B, Tabella C) are not part of this pilot.',
      'D':'Columns 413–572 (rest of Tabella D, Tabella E) are not part of this pilot.',
      'F':'Columns 581–622 (rest of Index F) are not part of this pilot.'}
def inl(s, fns):
    s=s.replace('&','&amp;').replace(' § ','\u00a0§\u00a0')  # src contains only <i>, <span class="rg"> tags otherwise
    def fn(m):
        return f'<span class="fn" data-n="{m[1]}">{fns[m[1]]}</span>'
    return re.sub(r'\[fn(\d+)\]', fn, s)
def lines_of(p):
    L=(W/f'src/p{p:03d}.txt').read_text().splitlines()
    fns={}
    for l in L:
        m=re.match(r'#fn (\d+) (.*)',l)
        if m: fns[m[1]]=inl(m[2],{})
    return [l for l in L if not l.startswith('#fn ')], fns
def cm(n, seen):
    lab=f'col. {n}'
    if n in seen: lab=f'col. {n} inf.'   # part II of Tab. D restarts in the lower half of col. 405
    seen.add(n)
    return f'<span class="cm">{lab}</span>'
curcol=[0]
def section(kind, pages, rh):
    out=[f'<section class="sec sec-{kind}" style="string-set: rh \'{rh}\'">']
    mode=None; open_block=None; seen=set(); pending=''
    def close():
        nonlocal open_block
        if open_block: out.append(open_block); open_block=None
    for p in pages:
        L,fns=lines_of(p)
        for l in L:
            if not l.strip(): continue
            tag,_,body=l.partition(' ') if l.startswith('#') else ('',None,l)
            if tag=='#col':
                curcol[0]=int(body); pending+=cm(int(body),seen); continue
            if tag=='#page':
                pending+=f'<span class="cm pm">p. {body}</span>'; continue
            if tag in ('#can','#tb','#ix'):
                mode=tag; continue
            body=corrig.apply(inl(body,fns),curcol[0],EMR)
            if tag in ('#tabtitle','#h2','#h3','#h4','#h5','#st','#sb','#pl','#prolhead','#gap'):
                close()
                if tag=='#tabtitle':
                    parts=body.split('|'); m=re.match(r'(\w) – (.*)',parts[0])
                    first=f'<span class="tl">{m[1]}</span> – {m[2]}' if m else parts[0]
                    out.append(f'<h1 class="tabtitle">{pending}<span class="t1">{first}</span>'+''.join(f'<br>{x}' for x in parts[1:])+'</h1>'); pending=''
                elif tag=='#prolhead':
                    out.append(f'<h1 class="prolhead">{pending}PROLEGOMENA<br><span class="ad">AD</span><br>CODICIS IURIS CANONICI FONTIUM<br>TABELLAS</h1><div class="shortrule"></div>'); pending=''
                elif tag=='#gap':
                    out.append('<div class="gap"></div>')
                else:
                    cls=tag[1:]
                    if cls=='h5': body=re.sub(r'^(\S+) –',r'<span class="gk">\1</span> –',body)
                    h={'h2':'h2','h3':'h3','h4':'h4','h5':'h4'}.get(cls,'p')
                    out.append(f'<{h} class="{cls}">{pending}{body.replace("|","<br>")}</{h}>'); pending=''
                continue
            if tag in ('#cont','#contj') and out and out[-1].endswith('</p>'):
                sep='' if tag=='#contj' else ' '
                out[-1]=out[-1][:-4]+sep+pending+body+'</p>'; pending=''; continue
            if tag in ('#p','#cont'):
                close(); out.append(f'<p class="{tag[1:]}">{pending}{body}</p>'); pending=''; continue
            if tag=='#n':
                close(); out.append(f'<p class="n">{pending}N. {body}</p>'); pending=''; continue
            if tag=='#r':
                close(); out.append(f'<p class="r">{pending}{body}</p>'); pending=''; continue
            # plain line: interpreted by mode
            if mode=='#can' and kind=='A':
                if not open_block: out.append('<div class="can">'); open_block='</div>'; first=True
                else: first=False
                m=re.match(r'(\d+)(.*)',body)
                lab='Can.' if first else '»'
                out.append(f'<div class="ce">{pending}<span class="dit">{lab}</span> {m[1]}{m[2]}</div>'); pending=''
            elif mode=='#tb' and kind=='B':
                if not open_block:
                    out.append('<table class="tb"><thead><tr><th>Fons</th><th></th><th>Codicis canones</th></tr></thead><tbody>'); open_block='</tbody></table>'
                c,d,refs=body.split('|')
                out.append(f'<tr><td class="c">{pending}{c},</td><td class="d">{d}</td><td class="refs"><span class="dash">–</span> can. {refs}</td></tr>'); pending=''
            elif mode=='#ix':
                if not open_block: out.append('<div class="ix">'); open_block='</div>'
                lvl=0
                while body.startswith('— '): lvl+=1; body=body[2:]
                dash='— '*lvl
                out.append(f'<p class="ie l{lvl}">{pending}{dash}{body}</p>'); pending=''
            else:
                close(); out.append(f'<p class="plain">{pending}{body}</p>'); pending=''
    close()
    if pending: out.append(f'<p>{pending}</p>')
    out.append(f'<p class="editorial">[{GAPS[kind]}]</p></section>')
    return '\n'.join(out)
TITLE=(W/'tools/title.html').read_text()
CSS=corrig.CSS+(W/'tools/book.css').read_text().replace('FONTDIR',str(W/'fonts'))
body=[TITLE]+[section(k,p,rh) for k,p,rh in SECTIONS]+[corrig.corrigenda(EMR)]
doc=f'''<!doctype html><html lang="la"><head><meta charset="utf-8"><title>Codicis Iuris Canonici Fontes, vol. IX: Tabellae (clean text, pilot)</title>
<meta name="author" content="Iustinianus Card. Serédi (ed.)"><meta name="description" content="Clean-text pilot edition; reflowed, original columns marked in the margin.">
<style>{CSS}</style></head><body>{"".join(body)}</body></html>'''
(W/'build/cicf9.html').write_text(doc)
from weasyprint import HTML
out=sys.argv[1] if len(sys.argv)>1 else str(W/'build/cicf9-pilot.pdf')
HTML(string=doc, base_url=str(W)).write_pdf(out)
print('wrote',out)
