"""Inspect archived seed-bearing tables, manifests and historical plan records."""
import csv,gzip,os,re,sys,json,zipfile
from collections import Counter
from launch import plan,BASE,require
from design import PREFIX
rows=list(plan())+list(plan(False,True))
seeds={x['graph_seed'] for x in rows}
for x in rows:seeds.update((x['spp_seed'],x['path_seed']))
assert len(seeds)==23520 and len({x['run_id'] for x in rows})==11200
ids={x['run_id'] for x in rows}
for x in rows:
 s=x['spp_seed']
 seeds.update([x['graph_seed']^0x6c8e9cf570932bd5,s^0x6c8e9cf570932bd5,~s,s^0x2de63a10ba821c7d])
assert len(seeds)==58240
# Also check low 48 bits for java.util.Random.
low={x%(1<<48) for x in seeds}
assert len(low)==len(seeds)
stats=Counter();warnings=[];hits=[];seen=set();examples=Counter()
def fail(e):warnings.append(str(e))
def check(file,v):
 try:n=int(v)
 except ValueError:
  if re.fullmatch(r'[+-]?\d+\.0+',v):n=int(v.split('.')[0])
  elif re.fullmatch(r'[+-]?[\d.]+[eE][+-]?\d+',v):
   from decimal import Decimal
   n=int(Decimal(v));stats['scientific_notation']+=1
  elif v in ('','NA','nan','None','NaN'):return
  else:
   stats['unparsed']+=1;examples[re.sub('[0-9]+','#',v)[:60]]+=1
   for number in re.findall(r'-?\d{12,20}',v):check(file,number)
   return
 stats['fields']+=1;seen.add(n)
 if n%(1<<48) in low:hits.append((file,n))
for base in ['app/out','output','analysis','docs','scripts']:
 for d,dirs,files in os.walk(base,onerror=fail):
  dirs[:]=[f for f in dirs if f not in {'node_modules','.git','__pycache__','dec22-additional','dec22'} and not os.path.isjunction(os.path.join(d,f))]
  for f in files:
   name=f.lower();path=os.path.join(d,f)
   if not name.endswith(('.csv','.csv.gz','.tsv','.json','.jsonl','.properties','.yaml','.yml')):continue
   try:
    with (gzip.open if name.endswith('.gz') else open)(path,'rt',encoding='utf-8-sig',errors='replace',newline='') as h:
     if name.endswith(('.csv','.csv.gz','.tsv')):
      tab=csv.reader(h,delimiter='\t' if name.endswith('tsv') else ',')
      keys=next(tab,[])
      ix=[i for i,k in enumerate(keys) if 'seed' in k.lower() and 'hash' not in k.lower()]
      ids_ix=[i for i,k in enumerate(keys) if k.lower().replace('_','')=='runid']
      if not ix and not ids_ix:continue
      stats[base]+=1
      for row in tab:
       for i in ids_ix:
        if i<len(row) and row[i].isdigit():
         stats['runids']+=1
         if int(row[i]) in ids:hits.append((path,row[i]))
       for i in ix:
        if i<len(row):check(path,row[i])
     else:
      for line in h:
       if 'seed' in line.lower():
        for v in re.findall(r'(?i)seed[\w-]*["\s:=]+(-?\d+)',line):check(path,v)
   except (OSError,csv.Error,ValueError) as e:warnings.append((path,str(e)))
 print(base,stats,len(warnings),flush=True)
record=dict(planned=len(seeds),existing_unique=len(seen),counts=dict(stats),conflicts=hits,warnings=warnings,examples=examples.most_common(20))
(BASE/'seedcheck_derived.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
print(len(seen),len(hits),len(warnings))
assert not hits
