"""Batch 2 layout: Kraken lines (+Tesseract split) -> reading-order items per page.
item: dict(where='span'|'L'|'R', col, text, x0,x1,y0,y1, ind (indent from column left), cen (centered), h)
Column numbers come from the page number (verified against the printed folios in the header)."""
import json, re, statistics, pathlib
W=pathlib.Path(__file__).resolve().parent.parent
NUMFIX=str.maketrans({'I':'1','l':'1','|':'1','i':'1','o':'0','O':'0','ó':'6'})
STAMP=re.compile(r'Vol\.\s*IX|BIBLIOTH|FACUL|CANGN|CANONIQ|DROIT C|INST[IH]T|PA[RE]IS|FINIS')
RANGES=[('TOC',19,26,None),('A',27,32,1),('B',97,190,141),('D',229,276,405),('E',277,312,501),('F',313,336,573),('G',337,337,621)]
def kind_of(p):
    for k,a,b,c0 in RANGES:
        if a<=p<=b: return k,(c0+2*(p-a) if c0 else None)
def page(p):
    L=json.load(open(W/f'lines/p{p:03d}.json'))
    try: sx=json.load(open(W/f'tess/p{p:03d}.json'))['split_x']
    except Exception: sx=None
    xs0=min(l['x0'] for l in L); xs1=max(l['x1'] for l in L)
    if not sx or not (xs0+0.3*(xs1-xs0)<sx<xs0+0.7*(xs1-xs0)): sx=(xs0+xs1)/2
    k,c0=kind_of(p)
    top=min(l['y0'] for l in L)
    hdr=[l for l in L if l['y0']<top+90 and len(l['text'])<12]
    nums=[int(x) for h in sorted(hdr,key=lambda l:l['x0']) for x in re.findall(r'\d{1,3}',h['text'].translate(NUMFIX))]
    body=[l for l in L if l not in hdr and not STAMP.search(l['text'])]
    hmed=statistics.median([l['y1']-l['y0'] for l in body]) if body else 80
    bot=max(l['y1'] for l in body) if body else 0
    # folio/signature at bottom: short digit-only line
    body=[l for l in body if not (l['y0']>bot-120 and re.fullmatch(r'[\s\d»I]{1,5}',l['text']) and l['x1']-l['x0']<220)]
    def side(l):
        if l['x0']<sx-60 and l['x1']>sx+60: return 'span'
        return 'L' if (l['x0']+l['x1'])/2<sx else 'R'
    for l in body: l['where']=side(l)
    spans=sorted([l for l in body if l['where']=='span'],key=lambda l:l['y0'])
    # bands between spanning lines
    cuts=[-1]+[l['y0'] for l in spans]+[10**9]
    out=[]; colL={'L':[l for l in body if l['where']=='L'],'R':[l for l in body if l['where']=='R']}
    left={s:(min((l['x0'] for l in v),default=0)) for s,v in colL.items()}
    right={s:(max((l['x1'] for l in v),default=0)) for s,v in colL.items()}
    for i in range(len(cuts)-1):
        a,b=cuts[i],cuts[i+1]
        if i>0: out.append(spans[i-1])
        for s in 'LR':
            seg=sorted([l for l in colL[s] if a<=(l['y0']+l['y1'])/2-0 and (l['y0']+l['y1'])/2<b],key=lambda l:l['y0'])
            out.extend(seg)
    for l in out:
        s=l['where']; lo,hi=(xs0,xs1) if s=='span' else (left[s],right[s])
        l['ind']=l['x0']-lo; l['cen']=abs(((l['x0']+l['x1'])/2)-(lo+hi)/2)<60 and l['ind']>40 and (hi-l['x1'])>40
        l['h']=l['y1']-l['y0']; l['col']=None if c0 is None else (c0 if s in('L','span') else c0+1)
    return dict(p=p,kind=k,c0=c0,header=nums,hmed=hmed,sx=sx,items=out)
if __name__=='__main__':
    import sys
    for p in map(int,sys.argv[1:]):
        d=page(p); print(p,d['kind'],d['c0'],d['header'])
        for l in d['items']: print(f"  {l['where']:4} {l['ind']:5} {'C' if l['cen'] else ' '} {l['text']}")
