"""Helpers shared by several tools. tools/check_dupes.py fails when a copy appears elsewhere."""
import html, re
from paths import WORK as W


def tag(e): return e.tag.split('}')[-1]
def esc(s): return html.escape(s,quote=False)
def vi(s): return re.sub(r'VI[°ºo](?![a-z])','VI<span class="ord">o</span>',s)     # item 10: ordinal indicator at render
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
def fmt_refs(lst): return '; '.join(f'{c}'+(f' § {", ".join(map(str,ss))}' if ss else '') for c,ss in lst)
