import json,re,gzip
from pathlib import Path
dest=Path('output/edgeplus/seedcheck.json')
folder=Path('output/method1-97200-v1/data/L=128/q=03/tmpxeqjx18w')
r=json.loads(dest.read_text())
assert len(r['errors'])==1 and folder.name in r['errors'][0]
count=0
for p in folder.rglob('*'):
 if p.is_file() and p.name.endswith(('.csv','.tsv','.csv.gz','.json','.jsonl','.ndjson','.properties')):
    data=gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes()
    vals=re.findall(rb'(?<!\d)-?\d{15,20}(?!\d)',data)
    assert not any(262600000000000<=int(v)%2**48<262600008000000 for v in vals)
    count+=1;r['tokens']+=len(vals)
assert count>0
r.update(files=r['files']+count,retry=r['errors'],retried_files=count,errors=[])
dest.write_text(json.dumps(r,indent=2))
print(r)
