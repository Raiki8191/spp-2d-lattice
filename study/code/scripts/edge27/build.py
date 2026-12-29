from core import *
def generate():
 t=Path('scripts/dec17/Trial.java').read_text(encoding='utf8')
 e=Path('scripts/edge25/Edge.java').read_text(encoding='utf8')
 def sub(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
 sim=t[t.index('    void simulate'):t.index('    class UF')]
 sim=sub(sim,'var found=', 'long now=nanoTime();var found=')
 sim=sub(sim,'if(found','search+=nanoTime()-now;if(found')
 sim=sub(sim,'for(int e:path)','now=nanoTime();for(int e:path)')
 sim=sub(sim,'ends[++accepted]=k;', 'ends[++accepted]=k;delete+=nanoTime()-now;')
 e=e.replace('Edge extends','Volume extends').replace('Edge(int','Volume(int').replace('new Edge(','new Volume(')
 e=sub(e,'    void observe()',sim+'    long search,delete,restore,abfs,bbfs,histo,pack,ioNs;\n    void observe()')
 e=sub(e,'int max=0;long total=0;','int max=0;long total=0; restore+=nanoTime()-start;')
 e=sub(e,'bfs(g,v,false,dist,queue);','long st=nanoTime();bfs(g,v,false,dist,queue);long ns=nanoTime()-st;if(a==0)abfs+=ns;else bbfs+=ns;st=nanoTime();')
 e=sub(e,'if(b==Math.min(limit,count)||b==limit/2){','for(int cap:new int[]{64,128,limit})if(b==Math.min(cap,count)){')
 e=sub(e,'out.append(id+","+a','out.append(cap+","+id+","+a')
 e=sub(e,'Math.max(1,b*(count-1))','Math.max(1L,(long)b*(count-1))')
 e=sub(e,'int sum=0;', 'long sum=0;').replace('sum==b*count','sum==(long)b*count')
 e=sub(e,',shell=new int[u.G];',';long[] shell=new long[u.G];')
 e=sub(e,"out.append('\\n');\n            }","out.append('\\n');\n            } histo+=nanoTime()-st;")
 e=sub(e,'"run,k,G','"cap,run,k,G')
 e=sub(e,'row.remove("spp");','''int edge=order[best-1];
                row.put("edge_id",edge);row.put("selected",shortcut[edge]);row.put("long_edge",distance(edge)>1);
                row.remove("spp");''')
 e=sub(e,'try(var z=new ZipOutputStream(new BufferedOutputStream(Files.newOutputStream(Path.of(args[6]),StandardOpenOption.CREATE_NEW))))','var buf=new ByteArrayOutputStream();try(var z=new ZipOutputStream(buf))')
 e=sub(e,'first&&i==0,z','false,z')
 e=sub(e,'long peak=', '''long st=nanoTime();Files.write(Path.of(args[6]),buf.toByteArray(),StandardOpenOption.CREATE_NEW);ioNs=nanoTime()-st;
        long peak=''')
 e=sub(e,'+" "+peak);','+" "+peak+" "+search+" "+delete+" "+restore+" "+abfs+" "+bbfs+" "+histo+" "+ioNs);')
 e=sub(e,'new Volume(Integer','long start=nanoTime();var obj=new Volume(Integer')
 e=sub(e,'Long.parseLong(a[3])).run(a);','Long.parseLong(a[3]));System.out.print((nanoTime()-start)+" ");obj.run(a);')
 (D/'Volume.java').write_text(e,encoding='utf8')
 sp.run(['javac','-encoding','UTF-8','-cp',old.base/'classes','-d',C,D/'Volume.java',*S.glob('*.java')],check=True)
java=['java','-Xmx1350m','-XX:+UseSerialGC','-cp',str(C)+';'+str(old.base/'classes')]
def execute(j,p):
 i,l,q,s,n,*_=j
 t=time.time()
 line=f'{i} {l} {q} {s} {n} 256 {p} all\n'
 x=sp.check_output([*java,'spp.Volume'],input=line,text=True).split()
 assert x.pop(1)==i
 stats=dict(zip('gen spp obs clock mass pack peak search delete restore A_BFS B_BFS hist io'.split(),[int(y)/1e9 for y in x],strict=True))
 stats['peak']*=1e9
 stats['otherSPP']=stats['spp']-stats['search']-stats['delete']
 stats.update(id=i,L=l,q=q,n=n,wall=time.time()-t,bytes=p.stat().st_size)
 read(p,j)
 return stats
def bench():
 import concurrent.futures as cf
 rows=[]
 for l in [512,1024]:
    js=[(f'T{l}q{u:05}_000',l,u/10000,271000001000000+l*10000+100*h,1) for h,u in enumerate([0,500,550,700,800,10000])]
    t=time.time()
    with cf.ThreadPoolExecutor(6) as pool:
        out=list(pool.map(lambda j:execute(j,D/'test'/(j[0]+uuid.uuid4().hex+'.zip')),js))
    for r in out:r['batch']=time.time()-t
    rows.extend(out)
    pd.DataFrame(rows).to_csv(D/'bench.csv',index=False)
    print(l,time.time()-t,mem(),flush=True)
if __name__=='__main__':
 generate()
 if 'bench' in sys.argv:bench()
