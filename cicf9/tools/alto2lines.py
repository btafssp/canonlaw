# ALTO -> lines JSON (bbox, text, word confidences), sorted by x-band then y
import sys, json, re, glob, os
import xml.etree.ElementTree as ET
def parse(fn):
    t=ET.parse(fn); r=t.getroot()
    ns={'a':r.tag.split('}')[0].strip('{')}
    out=[]
    for tl in r.iter('{%s}TextLine'%ns['a']):
        x=int(float(tl.get('HPOS')));y=int(float(tl.get('VPOS')));w=int(float(tl.get('WIDTH')));h=int(float(tl.get('HEIGHT')))
        words=[];confs=[]
        for s in tl.iter('{%s}String'%ns['a']):
            words.append(s.get('CONTENT')); c=s.get('WC'); confs.append(float(c) if c else None)
        out.append(dict(x0=x,y0=y,x1=x+w,y1=y+h,text=' '.join(words),wc=confs))
    return out
for fn in sorted(glob.glob('alto/p*.xml')):
    L=parse(fn); n=os.path.basename(fn)[:-4]
    json.dump(L,open(f'lines/{n}.json','w'),ensure_ascii=False,indent=0)
