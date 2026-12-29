from engine import *
folder=base/('batch-'+uuid.uuid4().hex[:6]);folder.mkdir()
with (folder/'times.csv').open('x',newline='') as f:
 w=csv.writer(f);w.writerow('id L q reps seconds spp observe clock mass save peak bytes threads'.split())
 with cf.ThreadPoolExecutor(6) as pool:
    for l in [128,256,512]:
        jobs=[job(l,q,3,10,'V') for q in [0,.05,.055,.07,1.,.08]]
        for r in pool.map(lambda j:execute(folder,j),jobs):w.writerow(r+[6]);f.flush()
close()
(base/'batch.txt').write_text(str(folder))
