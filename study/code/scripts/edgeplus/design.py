from engine import *
import random,statistics
def design():
    batches=[];conditions=[]
    rng=random.Random(26261225)
    for l in [128,256,512]:
        for q in (Q if l==512 else focus):
            g=400 if l<512 else 100 if q in focus+[0,1.] else 80 if q in [.07,.08,.09] else 40
            conditions.append((l,q,1 if q==0 else g,10*g if q==0 else 10,g*10,10*g+(1000 if l<512 else 0)))
            for i in range(g):
                batches.append(((i+rng.random())/g,job(l,q,i,10)))
    js=[j for _,j in sorted(batches)]
    with (base/'plan.csv').open('x',newline='') as f:
        w=csv.writer(f);w.writerow('id L q seed reps sources mode'.split());w.writerows(js)
    with (base/'conditions.csv').open('x',newline='') as f:
        w=csv.writer(f);w.writerow('L q independent_graphs repeats added cumulative'.split());w.writerows(conditions)
    times={};sizes={}
    for l in [128,256,512,1024]:
        p=Path((base/('batch.txt' if l<1024 else 'benchmark.txt')).read_text())
        with (p/'times.csv').open() as f:
            rows=[r for r in csv.DictReader(f) if int(r['L'])==l and int(r['threads'])==6]
        assert len(rows)==6
        times[l]=statistics.mean(float(r['seconds'])/int(r['reps']) for r in rows)
        sizes[l]=statistics.mean(int(r['bytes'])/int(r['reps']) for r in rows)
    total=sum(times[l]*n for l,q,g,r,n,c in conditions)/21600
    disk=sum(sizes[l]*n for l,q,g,r,n,c in conditions)
    info=dict(seconds=times,bytes=sizes,trials=sum(j[4] for j in js),predicted_sim_hours=total,archive_bytes=disk,
              original_proposal_hours=(35000*times[512]+32000*(times[128]+times[256])+2400*times[1024])/21600)
    print(info)
    (base/'estimate.json').write_text(json.dumps(info,indent=2))
if __name__=='__main__':design()
