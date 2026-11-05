import json, re
starts = {3:["Codicis Iuris Canonici canones eorumque","1. - In Tabella","Num. I Codicis","Num. II studiosos","2.- In Tabella"],
 4:["Num. I ex antiquo","Num. Il fontes","Num. III fontes","Num. IV simul","Num. V fontes"],
 5:["3. — In Tabella","Quod iam in specie","Ceterum monemus"],
 6:["Quandoque idem","Plura Concilia","Ex hac Tabella","4. — In Tabella D"]}
fixes = [("Num. Il ","Num. II "),("1o506","10506"),("luris","Iuris"),("Tabella CCodicis","Tabella C Codicis"),("Tabella Cfontes","Tabella C fontes"),(" quac"," quae")]
roman={3:"V",4:"VI",5:"VII",6:"VIII"}
log=[]
for p in (3,4,5,6):
    L=[l['text'] for l in json.load(open(f'lines/p{p:03d}.json'))]
    # drop heading / running head lines
    if p==3: L=L[4:]
    else: L=L[2:]
    out=[f"#page {roman[p]}"]
    if p==3: out.append("#prolhead")
    paras=[]; cur=None
    for t in L:
        if any(t.startswith(s) for s in starts[p]):
            if cur is not None: paras.append(cur)
            cur=t; continue
        if cur is None: cur="#cont "+t; continue
        if cur.endswith("¬"): cur=cur[:-1]+t
        else: cur=cur+" "+t
    paras.append(cur)
    for para in paras:
        para=para.replace("¬","")
        for a,b in fixes:
            if a in para: log.append(f"p{p:03d}: {a.strip()} -> {b.strip()}"); para=para.replace(a,b)
        para=re.sub(r'^(\d)\. ?[-—] ?', r'\1. – ', para)
        para=re.sub(r'\b(Tabell(?:a|is|am|ae)) ([A-F])\b', r'\1 <i>\2</i>', para)
        para=re.sub(r'\b(Ta-? ?bella) ([A-F])\b', r'\1 <i>\2</i>', para)
        para=para.replace("canonizantur","<i>canonizantur</i>").replace("nulliusve","<i>nulliusve</i>")
        para=para.replace("« ","«\u2009").replace(" »","\u2009»")
        if not para.startswith("#cont "): para="#p "+para
        out.append(para)
    open(f'src/p{p:03d}.txt','w').write("\n".join(out)+"\n")
print("\n".join(log))
