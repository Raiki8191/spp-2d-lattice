package spp;
import java.util.*;
import java.io.*;
import java.nio.file.*;
import java.util.zip.*;
import static java.lang.System.nanoTime;

public class Measure36 extends Trial {
    final int[] G;
    final double[] S;
    final long[] pairsAt,t;
    int best,drop,ties,jumpRequest,requestDrop;
    long sppNs,obsNs,timeNs,massNs;
    Measure36(int l,double q,long seed){
        super(l,null);
        var init=MethodOne.generate(L,q,new SplittableRandom(seed).split());
        var rng=new SplittableRandom(seed).split();
        int selected=0,nonlocal=0;
        for(int e=0;e<m;e++){
            edges[e][0]=init.graph().edgeSource(e);
            edges[e][1]=init.graph().edgeTarget(e);
            if(shortcut[e]=rng.nextDouble()<q)selected++;
            if(distance(e)>1)nonlocal++;
        }
        check(selected==init.selected());
        row.put("rewired",selected);row.put("q_real",selected/(double)m);row.put("nonlocal",nonlocal);
        G=new int[m+1];S=new double[m+1];pairsAt=new long[m+1];t=new long[m+1];
    }
    void simulate(long seed,boolean trace)throws IOException{
        long start=nanoTime();
        var g=new SimpleGraph(n,edges);
        var finder=new ExactFinder(g);
        var pairsRng=new SplittableRandom(seed);
        var pathsRng=new Random(seed+1);
        MethodOne.Pairs pairs=null;
        int next=0,miss=0,k=0;
        try(var out=new DataOutputStream(new BufferedOutputStream(trace?
            Files.newOutputStream(dir.resolve("paths.bin"),StandardOpenOption.CREATE_NEW):OutputStream.nullOutputStream()))){
            while(k<m){
                if(k>=next||miss>=256){
                    pairs=new MethodOne.Pairs(g);
                    next=k+Math.max(32,m/128);miss=0;
                }
                long pair=pairs.orderedPair(pairsRng.nextLong(pairs.cumulative[pairs.groups-1]));
                int u=(int)(pair>>>32),v=(int)pair;
                long now=nanoTime();var found=finder.find(u,v,n,pathsRng);
                search+=nanoTime()-now;if(found.isEmpty()){miss++;continue;}
                miss=0;
                int[] path=found.get().edgeIds();
                maxPath=Math.max(maxPath,path.length);
                if(trace){out.writeInt(u);out.writeInt(v);out.writeInt(path.length);}
                now=nanoTime();for(int e:path){
                    check(g.removeEdge(e));order[k++]=e;
                    if(trace)out.writeInt(e);
                }
                ends[++accepted]=k;delete+=nanoTime()-now;
            }
        }
        time("spp",start);
        row.put("accepted",accepted);row.put("max_path_length",maxPath);
    }
    long search,delete,restore,abfs,bbfs,histo,pack,ioNs;
    void observe(){
        long start=nanoTime();
        UF u=new UF();best=drop=ties=requestDrop=0;
        for(int k=m;k>=0;k--){
            G[k]=u.G;S[k]=u.S();pairsAt[k]=u.sum-n;
            if(k>0)u.add(order[k-1]);
        }
        int j=1;
        for(int k=1;k<=m;k++){
            int d=G[k-1]-G[k];
            if(d>drop){drop=d;best=k;ties=1;jumpRequest=j;}
            else if(d==drop)ties++;
            if(ends[j]==k){requestDrop=Math.max(requestDrop,G[ends[j-1]]-G[k]);j++;}
        }
        check(j==accepted+1&&best>0&&requestDrop>=drop);
        obsNs+=nanoTime()-start;
    }
    static long waitFor(double p,SplittableRandom rng){
        check(p>0&&p<=1);
        return p==1?1:1+(long)(Math.log1p(-rng.nextDouble())/Math.log1p(-p));
    }
    void clock(long seed,boolean one){
        long start=nanoTime();
        var rng=new SplittableRandom(seed);
        for(int j=1;j<=accepted;j++){
            int a=ends[j-1];
            double p=(one?2L*(m-a):pairsAt[a])/((double)n*(n-1));
            t[j]=Math.addExact(t[j-1],waitFor(p,rng));
        }
        timeNs+=nanoTime()-start;
    }
    void sensitivity(long seed){
        int[] original=order.clone();
        var rng=new SplittableRandom(seed);
        for(String key:List.of("reverse","shuffle")){
            System.arraycopy(original,0,order,0,m);
            for(int j=1;j<=accepted;j++){
                int a=ends[j-1],b=ends[j]-1;
                for(int i=b;i>a;i--){
                    int h=key.equals("reverse")?a+b-i:rng.nextInt(a,i+1);
                    if(key.equals("reverse")&&h>=i)break;
                    int tmp=order[i];order[i]=order[h];order[h]=tmp;
                }
            }
            observe();row.put(key+"_J",drop/(double)n);row.put(key+"_k",best);
            row.put(key+"_P",G[best-1]/(double)n);row.put(key+"_S",S[best-1]);
        }
        System.arraycopy(original,0,order,0,m);
    }
    void mass(int a,long seed,int limit,String id,StringBuilder out,boolean representative,ZipOutputStream z)throws IOException{
        long start=nanoTime();
        UF u=state(a,false);check(u.G==G[a]&&u.S()==S[a]);
        var g=new SimpleGraph(n,edges);
        for(int i=0;i<a;i++)check(g.removeEdge(order[i]));
        int root=u.gcc(),all=0,inside=0;
        if(representative){
            z.putNextEntry(new ZipEntry("before.bin"));
            var data=new DataOutputStream(z);
            for(int e=0;e<m;e++){
                data.writeInt(edges[e][0]);data.writeInt(edges[e][1]);
                data.writeBoolean(shortcut[e]);data.writeBoolean(g.isEdgeActive(e));
            }
            z.closeEntry();
        }
        for(int i=a;i<m;i++){
            int e=order[i];if(shortcut[e]){all++;if(u.root(edges[e][0])==root)inside++;}
        }
        int[] vertices=new int[u.G],dist=new int[n],queue=new int[n];long[] shell=new long[u.G];
        int count=0;
        for(int v=0;v<n;v++)if(u.root(v)==root)vertices[count++]=v;
        check(count==u.G);
        var rng=new SplittableRandom(seed);
        int max=0;long total=0; restore+=nanoTime()-start;
        for(int i=0;i<Math.min(limit,count);i++){
            int h=rng.nextInt(i,count),v=vertices[h];vertices[h]=vertices[i];vertices[i]=v;
            long st=nanoTime();bfs(g,v,false,dist,queue);long ns=nanoTime()-st;if(a==0)abfs+=ns;else bbfs+=ns;st=nanoTime();
            for(int w:vertices){int d=dist[w];shell[d]++;max=Math.max(max,d);total+=d;}
            int b=i+1;
            for(int cap:new int[]{64})if(b==Math.min(cap,count)){
                out.append(cap+","+id+","+a+","+count+","+all+","+inside+","+b+","+max+","+
                    total/(double)Math.max(1L,(long)b*(count-1))+",");
                long sum=0;
                for(int d=0;d<=max;d++){
                    sum+=shell[d];out.append(shell[d]+":"+sum+" ");
                }
                check(sum==(long)b*count);out.append('\n');
            } histo+=nanoTime()-st;
        }
        massNs+=nanoTime()-start;
    }
    static void put(ZipOutputStream z,String name,StringBuilder content)throws IOException{
        z.putNextEntry(new ZipEntry(name));z.write(content.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));z.closeEntry();
    }
    static final int R=4096,T=513;
    static String signature(long[] keys)throws Exception{
        var md=java.security.MessageDigest.getInstance("SHA-256");
        var buf=java.nio.ByteBuffer.allocate(8192);
        for(long x:keys){if(!buf.hasRemaining()){md.update(buf.array());buf.clear();}buf.putLong(x);}
        md.update(buf.array(),0,buf.position());
        return HexFormat.of().formatHex(md.digest());
    }
    String fingerprint()throws Exception{
        long[] keys=new long[m];
        for(int i=0;i<m;i++)keys[i]=MethodOne.key(edges[i][0],edges[i][1]);
        Arrays.sort(keys);return signature(keys);
    }
    void run(String[] args)throws Exception{
        String id=args[0];long seed=Long.parseLong(args[3]);
        int reps=Integer.parseInt(args[4]),limit=Integer.parseInt(args[5]);
        boolean first=id.endsWith("_000");
        double[][] curves=new double[8][R+1];
        StringBuilder stats=new StringBuilder(),hist=new StringBuilder("cap,run,k,G,shortcuts,inside,sources,maxdist,ell,shell_cumulative\n");
        long saveNs=0;
        var buf=new ByteArrayOutputStream();try(var z=new ZipOutputStream(buf)){
            z.setLevel(2);
            for(int i=0;i<reps;i++){
                long s=seed+10*i+1,start=nanoTime();
                accepted=maxPath=0;
                simulate(s,false);sppNs+=nanoTime()-start;
                if(first&&i==0)sensitivity(s+4);
                else for(String tag:List.of("reverse","shuffle"))for(String k:List.of("_J","_k","_P","_S"))row.put(tag+k,"");
                observe();clock(s+2,false);
                int j=jumpRequest,a=ends[j-1],b=ends[j];
                if(i==0)row.put("graph_hash",fingerprint());
                int earliest=0,maxDrop=-1,num=0;
                for(int y=1;y<=m;y++){
                    int delta=G[y-1]-G[y];check(delta>=0);
                    if(delta>maxDrop){maxDrop=delta;earliest=y;num=1;}
                    else if(delta==maxDrop)num++;
                }
                check(earliest==best&&maxDrop==drop&&num==ties&&a<best&&best<=b);
                row.put("order_hash",signature(Arrays.stream(order).asLongStream().toArray()));
                String run=id+"_"+i;
                row.put("run",run);row.put("graph_seed",seed);row.put("pair_seed",s);row.put("path_seed",s+1);
                row.put("time_seed",s+2);row.put("mass_seed",s+3);row.put("order_seed",s+4);
                row.put("k",best);row.put("ties",ties);row.put("J",drop/(double)n);row.put("J_request",requestDrop/(double)n);
                row.put("Pm",G[best-1]/(double)n);row.put("Pp",G[best]/(double)n);
                row.put("Sm",S[best-1]);row.put("Sp",S[best]);
                row.put("rm",(best-1)/(double)m);row.put("rp",best/(double)m);
                row.put("tc",t[j]);row.put("previous_t",t[j]-1);row.put("last_success",t[j-1]);
                row.put("success_index",j);row.put("position",best-a);row.put("length",b-a);
                row.put("t_end",t[accepted]);row.put("failures",t[accepted]-accepted);row.put("removed",m);
                int edge=order[best-1];
                row.put("edge_id",edge);row.put("selected",shortcut[edge]);row.put("long_edge",distance(edge)>1);
                row.remove("spp");
                if(i==0)stats.append(String.join(",",row.keySet())+"\n");
                stats.append(String.join(",",row.values().stream().map(Object::toString).toList())+"\n");
                if(i==0&&(Double.parseDouble(args[2])!=0||first))mass(0,seed+99,limit,id,hist,false,z);
                if(i==0||args[7].equals("all"))mass(best-1,s+3,limit,run,hist,false,z);
                start=nanoTime();
                for(int x=0;x<=R;x++){
                    int k=(int)((long)x*m/R);
                    curves[0][x]+=G[k]/(double)n;curves[1][x]+=S[k];
                    k=best+(int)Math.floor((x-R/2)*(double)m/R);
                    if(k>=0&&k<=m){curves[2][x]+=G[k]/(double)n;curves[3][x]+=S[k];curves[4][x]++;}
                }
                int e=0;
                for(int x=0;x<T;x++){
                    long at=Math.round(Math.pow(2,x/12.0));
                    while(e<accepted&&t[e+1]<=at)e++;
                    int k=ends[e];curves[5][x]+=k/(double)m;curves[6][x]+=G[k]/(double)n;curves[7][x]+=S[k];
                }
                obsNs+=nanoTime()-start;
            }
            long start=nanoTime();
            put(z,"stats.csv",stats);put(z,"mass.csv",hist);
            z.putNextEntry(new ZipEntry("curves"));
            var data=new DataOutputStream(z);
            for(int i=0;i<8;i++)for(int x=0;x<(i<5?R+1:T);x++)data.writeDouble(curves[i][x]);
            z.closeEntry();z.finish();z.flush();saveNs=nanoTime()-start;
        }
        long st=nanoTime();Files.write(Path.of(args[6]),buf.toByteArray(),StandardOpenOption.CREATE_NEW);ioNs=nanoTime()-st;
        long peak=java.lang.management.ManagementFactory.getMemoryPoolMXBeans().stream().mapToLong(p->p.getPeakUsage().getUsed()).sum();
        System.out.println(id+" "+sppNs+" "+obsNs+" "+timeNs+" "+massNs+" "+saveNs+" "+peak+" "+search+" "+delete+" "+restore+" "+abfs+" "+bbfs+" "+histo+" "+ioNs);
    }
    public static void main(String[] args)throws Exception{
        var in=new BufferedReader(new InputStreamReader(System.in));
        for(String line;(line=in.readLine())!=null;){
            String[] a=line.split(" ");
            long start=nanoTime();var obj=new Measure36(Integer.parseInt(a[1]),Double.parseDouble(a[2]),Long.parseLong(a[3]));System.out.print((nanoTime()-start)+" ");obj.run(a);
        }
    }
}
