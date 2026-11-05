# image-checked repairs for src-b2/E.txt (run after b2_D.py); logged to logs/b2-autoresolved.tsv (tag Efix)
import re
from pathlib import Path
W=Path.home()/'scans-work-cicf9'; f=W/'src-b2/E.txt'; L=f.read_text().splitlines(); LOG=[]
REP={'#pl 5, X (IV, 4).|c.':['#r c. 5, X (IV, 4)'],'#pl (V, 18)':['#r c. 5, X (V, 18)'],'#pl C.':[],
 '#pl X (IV, 2)':['#r c. 5, X (IV, 2)'],'#h3 1 – OMNES EPISCOPI C. S. D. XXXII':['#h3 1 – OMNES EPISCOPI','#r c. 5, D. XXXII'],
 '#h3 1 – OMNES FIDELES 6. 6. D. LXXXIII':['#h3 1 – OMNES FIDELES','#r c. 6, D. LXXXIII'],'#pl 1 N. 4920':['#n 4920'],
 '#pl C. S, C. II, q. 2':['#r c. 5, C. II, q. 2'],'#h4 c – REGIONES ORIENTALES':['#h4 e – REGIONES ORIENTALES'],
 '#h4 b – D- ASIA MERIDIONALIS':['#h4 b – ASIA MERIDIONALIS'],'#h4 c – - AMERICA MERIDIONALIS':['#h4 c – AMERICA MERIDIONALIS']}
SUB=[('CANONICIS FONTES','CANONICI FONTES'),('ORDINARHS','ORDINARIIS'),('RELIGIOSIIN ','RELIGIOSI IN '),('Constantino politanus','Constantinopolitanus'),('Tertii Ordines saeculares','Tertii Ordines Saeculares')]
out=[]
for l in L:
    if l in REP:
        LOG.append(f'Efix\t\t\tline\t{l}\t{" / ".join(REP[l]) or "(merged)"}\timage check (segment split/lost in OCR)\t0.90\t'); out+=REP[l]; continue
    m=re.match(r'(#r .*?) AD QUAS FONTES REFERUNTUR$',l)
    if m:
        h=max(i for i,x in enumerate(out) if x.startswith('#h2 '))
        out[h]=out[h].rstrip(',')+(', ' if out[h].endswith(',') else ' ')+'AD QUAS FONTES REFERUNTUR'
        LOG.append(f'Efix\t\t\tline\t{l}\theading continuation moved to {out[h][:30]}\timage check\t0.95\t'); l=m[1]
    for a,b in SUB:
        if a in l: LOG.append(f'Efix\t\t\tword\t{a}\t{b}\trules (OCR word fix)\t0.95\t'); l=l.replace(a,b)
    out.append(l)
f.write_text('\n'.join(out)+'\n')
af=W/'logs/b2-autoresolved.tsv'; keep=[x for x in af.read_text().splitlines() if not x.startswith('Efix\t')]
af.write_text('\n'.join(keep+LOG)+'\n'); print(len(LOG))
