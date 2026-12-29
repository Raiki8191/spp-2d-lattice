"""Compare the entire allocated seed block with recorded numeric tokens, modulo 2^48."""
from pathlib import Path
import re,gzip,os,json
root=Path('output/edgeplus')
start=262600000000000
pattern=re.compile(rb'(?<!\d)-?\d{15,20}(?!\d)')
hits=[];errors=[];count=0;tokens=0
for top in ('app/out','output','analysis','docs','scripts'):
 for dirname,dirs,files in os.walk(top,onerror=lambda e:errors.append(str(e))):
    if Path(dirname)==root:dirs.clear();continue
    for f in files:
        if not f.lower().endswith(('.csv','.tsv','.csv.gz','.json','.jsonl','.ndjson','.properties')):continue
        p=Path(dirname)/f
        try:
            with (gzip.open if f.endswith('.gz') else open)(p,'rb') as stream:
                tail=b''
                while chunk:=stream.read(1<<20):
                    data=tail+chunk
                    for x in pattern.finditer(data):
                        if x.end()==len(data):continue
                        tokens+=1
                        if start<=int(x[0])%(1<<48)<start+8000000:hits.append([str(p),x[0].decode()])
                    tail=data[-24:]
                if tail:
                    for x in pattern.findall(tail):
                        if start<=int(x)%(1<<48)<start+8000000:hits.append([str(p),x.decode()])
            count+=1
        except OSError as e:errors.append(str(e))
r=dict(files=count,tokens=tokens,overlap=hits[:20],errors=errors[:20])
print(r)
(root/'seedcheck.json').write_text(json.dumps(r,indent=2))
assert not hits and not errors
