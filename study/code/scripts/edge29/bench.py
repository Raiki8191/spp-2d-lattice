from base29 import *
import concurrent.futures as cf
jobs=[(f'Z{l}q{u:05}_000',l,u/10000,279200000000000+100*(l*10+h),1) for l in [512,256,128,64,32] for h,u in enumerate(U)]
with cf.ThreadPoolExecutor(5) as pool:
 t=time.time()
 b=list(pool.map(lambda j:execute(j,H/(j[0]+'.zip')),jobs))
 print(time.time()-t,mem())
 pd.DataFrame(b).to_csv(H/'bench.csv',index=False)
