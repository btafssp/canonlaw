# generic ref-line repairs for src-b2/D.txt and E.txt (run after b2_D.py and b2_Efix.py); log tag DEfix
import re
from pathlib import Path
W=Path.home()/'scans-work-cicf9'; LOG=[]
DIG=[(r'\((?=[IVX]+, )([IVX]+), I\)',r'(\1, 1)'),(r'\(([IVX]+), 1I\)',r'(\1, 11)'),(r'\(([IVX]+), (s0|so)\)',r'(\1, 50)'),
 (r'q\. [óo]́?$','q. 6'),(r'q\. 6́$','q. 6'),(r'q\. s$','q. 5'),(r'q\.(\d)',r'q. \1'),(r'q\. (\d+)-$',r'q. \1'),(r'^c\. I, ','c. 1, '),
 (r', xX \(',', X ('),(r'^c\. (\d+),(\d)',r'c. \1, \2'),(r'X \((\w+), (\d+)\.$',r'X (\1, \2)'),(r' \(2\)$',' (?)'),
 (r'X ([IV]+), (\d+)\)',r'X (\1, \2)'),(r'^c\. 18, 11L C\.','c. 18, 111, C.'),(r'^c\. 11, X \(I, o\)$','c. 11, X (I, 9)'),
 (r'^c (\d)',r'c. \1'),(r'^c, (\d)',r'c. \1'),(r'^c\. 8, 9$','c. 8, X (I, 9)'),(r'VIº°','VIº'),(r'\(II, r2\)','(II, 12)'),(r', de poenit\.$',', <i>de poenit.</i>'),(r'(\d)\)\.$',r'\1)')]
def lead(r):
    r=re.sub(r'^(c\.|C\.|E\.|—\.)\s*[S]\.?[,.]?\s*','c. 5, ',r); r=re.sub(r'^(C\.|E\.|—\.)\s*','c. ',r)
    if re.match(r'^\d',r): r='c. '+r
    return r
for fn in ('D','E'):
    f=W/f'src-b2/{fn}.txt'; out=[]
    for l in f.read_text().splitlines():
        if l.startswith('#r '):
            m=re.match(r'^(#r .*?(?:\)|D\. [IVXLC]+|q\. \d+|</i>))\.?\s+(?!et |in |\(\?\))(\S.*)$',l)
            if m and not m[2].startswith(('<i>','de ')):
                a,b=m[1],m[2].strip()
                b=re.sub(r'\s+C\.$','',b)
                if re.match(r'^(c\.|C\.|E\.|—\.|\d)',b): b='#r '+lead(b)
                else: b='#pl '+b
                LOG.append(f'DEfix\t{fn}\t\tline\t{l}\t{a} / {b}\trules (two lines merged by OCR, split)\t0.85\t'); ls=[a,b]
            else: ls=[l]
            for x in ls:
                y=x
                for p_,r_ in DIG:
                    y=('#r ' if y.startswith('#r ') else '')+re.sub(p_,r_,y[3:]) if y.startswith('#r ') else y
                if y!=x: LOG.append(f'DEfix\t{fn}\t\tref\t{x}\t{y}\trules (ref form/digit) + image check\t0.90\t')
                out.append(y)
        else: out.append(l)
    if fn=='E':
        i=out.index('#pl ADIACENTIBUS'); out[i-1]+=' ADIACENTIBUS'; del out[i]
        i=out.index('#pl ADIACENTIBUS'); out[i]='#h5 β – PENINSULA ITALICA CUM INSULIS ADIACENTIBUS'
        LOG.append('DEfix\tE\t\theading\tADIACENTIBUS (lost β heading)\t#h5 β – PENINSULA ITALICA CUM INSULIS ADIACENTIBUS\tcross-reference (TOC + parallel section IV) + image check\t0.90\t')
        i=out.index('#pl ADIACENTIBUS'); out[i-1]+=' ADIACENTIBUS'; del out[i]
        out=[('#r c. 16, ‡(I, 33)' if x=='#r c. 16, (I, 33)' else x) for x in out]
    f.write_text('\n'.join(out)+'\n')
af=W/'logs/b2-autoresolved.tsv'; keep=[x for x in af.read_text().splitlines() if not x.startswith('DEfix\t')]
af.write_text('\n'.join(keep+LOG)+'\n'); print(len(LOG))
