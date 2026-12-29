"""Compile a bounded teaching example in a fresh temporary directory. JDK 21, Python 3.10+."""
import argparse, pathlib, subprocess, tempfile, statistics
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--L',type=int,default=4,choices=range(3,13))
p.add_argument('--q',type=float,default=.05)
p.add_argument('--seed',type=int,default=29402)
p.add_argument('--runs',type=int,default=1,choices=range(1,11))
a=p.parse_args()
if not 0<=a.q<=1 or not 0<=a.seed<2**63-100:p.error('q or seed out of bounds')
here=pathlib.Path(__file__).resolve().parent
src=here.parent/'study/code'
files=sorted((src/'app/src/main/java/spp').glob('*.java'))
files += [src/'scripts'/f for f in ('method1/MethodOne.java','dec17/Trial.java','dec17/ExactFinder.java','edge25/Edge.java')]
files += [here/'Lab.java']
with tempfile.TemporaryDirectory(prefix='spp-demo-') as tmp:
    subprocess.run(['javac','-J-Xmx256m','-J-XX:ActiveProcessorCount=1','-encoding','UTF-8','-d',tmp,*files],check=True)
    text=subprocess.check_output(['java','-Xmx96m','-XX:ActiveProcessorCount=1','-cp',tmp,'spp.Lab',
                                  str(a.L),str(a.q),str(a.seed),str(a.runs)],text=True)
print(text,end='')
print('columns: result,rep,k,ties,Pm,Pp,Sm,Sp,J,J_request')
records=[x.split(',') for x in text.splitlines() if x.startswith('result,')]
if len(records)!=a.runs:raise ValueError('Missing history')
print('mean J =',statistics.mean(float(x[-2]) for x in records))
