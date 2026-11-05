"""Build, find column pairs whose page spilled (header pair repeated on >1 page), tighten those pages (tight.json), repeat.
Column numbers sit in the page header: left = 2k-1, right = 2k."""
import subprocess,json,sys,pathlib,pymupdf
W=pathlib.Path(__file__).resolve().parent.parent; TF=W/'tools/tight.json'; out=sys.argv[1]
for it in range(10):
    subprocess.run([sys.executable,str(W/'tools/build_full.py'),out],check=True,capture_output=True)
    d=pymupdf.open(out); pages={}
    for i,p in enumerate(d):
        for b in p.get_text('dict')['blocks']:
            for ln in b.get('lines',[]):
                t=''.join(s['text'] for s in ln['spans']).strip()
                if t.isdigit() and ln['bbox'][1]<50 and ln['bbox'][0]<p.rect.width/3 and int(t)%2: pages.setdefault((int(t)+1)//2,[]).append(i)
    T=json.loads(TF.read_text()) if TF.exists() else {}
    bad=[k for k,v in pages.items() if len(v)>1]
    missing=[k for k in range(1,312) if k not in pages]
    print(it,len(d),'spill',bad,'missing',missing[:20],flush=True)
    if not bad: break
    for k in bad: T[str(k)]=min(9,T.get(str(k),0)+1)
    TF.write_text(json.dumps(T))
