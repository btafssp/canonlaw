import sys;sys.path.insert(0,'tools');import b2_glyph as G,collections,re
cm=collections.Counter();bad=[];nl=nm=0
for p in map(int,sys.argv[1:]):
    for line in G.lines(p):
        nl+=1;ref=G.line_refs(p,line)
        if not ref: continue
        nm+=1
        for wd in ref[3]:
            w=''.join(c for c,_ in wd).rstrip(';,.')
            if not re.fullmatch(r'\d{2,4}',w): continue
            for c,b in wd:
                if c.isdigit() and b:
                    k=G.cls_of(ref,b,p,strict=True)
                    if k is None: cm['abst']+=1; continue
                    cm[(G.CLS[c],k)]+=1
                    if G.CLS[c]!=k: bad.append((p,line['txt'][:40],w,c,k))
ab=cm.pop('abst',0);tot=sum(cm.values()); print(nl,nm,tot,'abstain',ab, round(sum(v for (a,b),v in cm.items() if a==b)/tot,4), dict(cm))
for x in bad[:10]: print(x)
