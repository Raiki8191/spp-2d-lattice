from precision import *
results=[]
for u in (5,6,7):
 gate();l=1024
 g=F/'final-6274f55/trials.csv' if u==7 else T/'measurements.csv.gz'
 ids=sorted({x['block'] for x in rows(g) if key(x)==(u,l) and x['state']=='B' and x.get('cap','64')=='64'})
 d=raw(ids,u,l);n=len(ids)
 z=dense(list(d['B',64].values())).reshape(n,10,-1).mean(1)
 rng=np.random.default_rng(3560000+u)
 for goal in sorted(set([n,30,50,100])):
  w=rng.multinomial(goal,np.full(n,1/n),B)
  b=D(w@z);m,r=peak(b);x=D(z.mean(0))
  results.append(dict(q=u/100,graphs=goal,add_runs=(goal-n)*10,se_D8=b[:,8].std(),se_max=m.std(),median_r=np.median(r),r_low=ci(r)[0],r_high=ci(r)[1],bias=m.mean()-x.max(),sd_r=r.std()))
  print(u,goal,*[round(t,6) for t in (b[:,8].std(),m.std(),r.std(),m.mean()-x.max())])
  del b
save('forecast',results)
