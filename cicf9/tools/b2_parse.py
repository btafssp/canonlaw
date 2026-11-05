import json,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent)); import b1_parse as P
for p in map(int,sys.argv[1:]):
    json.dump(P.page(p),open(f'{P.W}/b2/p{p:03d}.raw.json','w'),ensure_ascii=False,indent=0)
