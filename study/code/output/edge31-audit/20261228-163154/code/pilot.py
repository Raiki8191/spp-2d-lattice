from compare import *
import subprocess
data=read(O/'small/sample.csv').query('type==0 and id<6').copy()
data['run']='small'+data.seed.astype(str)
lines=[f'{x.run} {x.L} {x.q} {x.seed} {x.seed+1} 0' for x in data.itertuples()]
cp=';'.join(str(d/'classes') for d in (O,D,E))
res=subprocess.run(['java','-Xmx128m','-cp',cp,'spp.Audit',O/'small'],text=True,input='\n'.join(lines)+'\n',stdout=subprocess.PIPE,check=True)
out=O/'pilot';out.mkdir(exist_ok=True)
(out/'matched.csv').write_text(open(O/'replay.csv').readline()+res.stdout)
b=data.merge(read(out/'matched.csv'),on='run',validate='1:1')
assert len(b)==168 and (b.J==b.e_J).all() and (b.request==b.r_J).all()
plot(b,out,[4,8,16,32])
