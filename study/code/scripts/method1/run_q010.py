from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import pandas as pd
import production

if __name__=='__main__':
    production.out=Path('app/out/method1-q010-production')
    plan=pd.read_csv('app/out/method1-q010-pilot/candidate_plan.csv')
    assert len(plan)==plan.seed.nunique()==1200 and plan.groupby(['L','C']).size().eq(100).all()
    pilot=pd.read_csv('app/out/method1-q010-pilot/benchmark.csv')
    assert not set(plan.seed)&set(pilot.seed)
    with ThreadPoolExecutor(4) as h, ThreadPoolExecutor(2) as o:
        futures=[]
        for r in plan.sort_values('run').itertuples():
            assert r.q==.1 and r.N==r.L**2
            pool=h if r.L==512 and r.C==r.N else o
            futures.append(pool.submit(production.trial,(r.L,r.q,r.C,r.run,r.seed)))
        for f in as_completed(futures):f.result()
