package spp;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import static java.lang.System.nanoTime;

public class Trial {
    final int L,n,m;
    final int[][] edges;
    final boolean[] shortcut;
    final int[] order,ends;
    int accepted,maxPath;
    final Path dir;
    final Map<String,Object> row=new LinkedHashMap<>();
    Trial(int l,Path dir){
        L=l;n=L*L;m=2*n;this.dir=dir;
        edges=new int[m][2];shortcut=new boolean[m];
        order=new int[m];ends=new int[m+1];
    }
    static void check(boolean ok){if(!ok)throw new AssertionError();}
    void time(String key,long start){row.put(key,(nanoTime()-start)*1e-9);}
    void save() throws IOException {
        Files.writeString(dir.resolve("stats.csv"),String.join(",",row.keySet())+"\n"+
            String.join(",",row.values().stream().map(Object::toString).toList())+"\n",StandardOpenOption.CREATE_NEW);
    }
    void generate(double q,long seed)throws IOException{
        long start=nanoTime();
        var init=MethodOne.generate(L,q,new SplittableRandom(seed).split());
        // Replay exactly the m Bernoulli draws, before endpoint sampling.
        var rng=new SplittableRandom(seed).split();
        int count=0;
        try(var out=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(dir.resolve("graph.bin"),StandardOpenOption.CREATE_NEW)))){
            for(int e=0;e<m;e++){
                out.writeInt(edges[e][0]=init.graph().edgeSource(e));
                out.writeInt(edges[e][1]=init.graph().edgeTarget(e));
                out.writeBoolean(shortcut[e]=rng.nextDouble()<q);
                if(shortcut[e])count++;
            }
        }
        check(init.selected()==count);
        time("generation",start);
        var initial=snapshot(m,"initial",0,0,null);
        sample(init.graph(),initial,seed,64,"initial");
        save();
    }
    void load(Path file)throws IOException{
        try(var in=new DataInputStream(new BufferedInputStream(Files.newInputStream(file)))){
            for(int i=0;i<m;i++){
                edges[i][0]=in.readInt();edges[i][1]=in.readInt();shortcut[i]=in.readBoolean();
            }
            check(in.read()==-1);
        }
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
                var found=finder.find(u,v,n,pathsRng);
                if(found.isEmpty()){miss++;continue;}
                miss=0;
                int[] path=found.get().edgeIds();
                maxPath=Math.max(maxPath,path.length);
                if(trace){out.writeInt(u);out.writeInt(v);out.writeInt(path.length);}
                for(int e:path){
                    check(g.removeEdge(e));order[k++]=e;
                    if(trace)out.writeInt(e);
                }
                ends[++accepted]=k;
            }
        }
        time("spp",start);
        row.put("accepted",accepted);row.put("max_path_length",maxPath);
    }
    class UF {
        int[] p=new int[n];
        long sum=n;
        int G=1;
        UF(){Arrays.fill(p,-1);}
        int root(int v){return p[v]<0?v:(p[v]=root(p[v]));}
        void add(int e){
            int a=root(edges[e][0]),b=root(edges[e][1]);
            if(a==b)return;
            if(p[a]>p[b]){int t=a;a=b;b=t;}
            sum+=2L*p[a]*p[b];p[a]+=p[b];p[b]=a;G=Math.max(G,-p[a]);
        }
        double S(){return G==n?0:(sum-(long)G*G)/(double)(n-G);}
        int gcc(){for(int i=0;i<n;i++)if(-p[root(i)]==G)return root(i);throw new AssertionError();}
    }
    int distance(int e){
        int a=edges[e][0],b=edges[e][1];
        int dx=Math.abs(a%L-b%L),dy=Math.abs(a/L-b/L);
        return Math.min(dx,L-dx)+Math.min(dy,L-dy);
    }
    final Map<String,int[]> hist=new LinkedHashMap<>();
    int[] bins(String key){var h=new int[L+1];hist.put(key,h);return h;}
    static Object ratio(int a,int b){return b==0?"NA":a/(double)b;}
    UF snapshot(int remaining,String tag,int a0,int b0,UF uf){
        if(uf==null){uf=new UF();for(int e=0;e<m;e++)uf.add(e);}
        int root=uf.gcc(),b=0,ag=0,bg=0;
        int[] all=bins(tag),inside=bins(tag+"_gcc");
        for(int i=m-remaining;i<m;i++){
            int e=tag.equals("initial")?i:order[i];
            boolean in=uf.root(edges[e][0])==root;
            check(uf.root(edges[e][0])==uf.root(edges[e][1]));
            if(shortcut[e]){
                b++;int d=distance(e);all[d]++;
                if(in){inside[d]++;bg++;}
            }else if(in)ag++;
        }
        int a=remaining-b;
        if(tag.equals("initial")){a0=a;b0=b;}
        row.put("G_"+tag,uf.G);row.put("P_"+tag,uf.G/(double)n);
        row.put("sum2_"+tag,uf.sum);row.put("S_"+tag,uf.S());
        row.put("local_"+tag,a);row.put("short_"+tag,b);
        row.put("local_survival_"+tag,ratio(a,a0));row.put("short_survival_"+tag,ratio(b,b0));
        row.put("local_gcc_"+tag,ag);row.put("short_gcc_"+tag,bg);
        row.put("rho_short_"+tag,bg/(double)uf.G);
        return uf;
    }
    void sample(SimpleGraph g,UF uf,long seed,int count,String tag)throws IOException{
        long start=nanoTime();
        int root=uf.gcc(),size=uf.G,t=0;
        int[] vertices=new int[size],queue=new int[size],dist=new int[n];
        for(int v=0;v<n;v++)if(uf.root(v)==root)vertices[t++]=v;
        check(t==size);
        var rng=new SplittableRandom(seed^0x6c8e9cf570932bd5L);
        double sum=0,sq=0;
        int k=Math.min(count,size);
        for(int i=0;i<k;i++){
            int j=i+rng.nextInt(size-i),s=vertices[j];vertices[j]=vertices[i];vertices[i]=s;
            Arrays.fill(dist,-1);dist[s]=0;queue[0]=s;
            int tail=1;long total=0;
            for(int h=0;h<tail;h++){
                int v=queue[h];
                for(int a=0;a<g.degree(v);a++){
                    int w=g.neighbor(v,a);
                    if(dist[w]<0&&g.isEdgeActive(g.edgeId(v,a))){
                        total+=(dist[w]=dist[v]+1);queue[tail++]=w;
                    }
                }
            }
            check(tail==size);
            double x=total/(double)(size-1);sum+=x;sq+=x*x;
            int r=i+1;
            if(r==k||r==8||r==16||r==32){
                String key=tag+"_"+r;
                row.put("ell_"+key,size==1?"NA":sum/r);
                row.put("se_"+key,r<2?"NA":Math.sqrt(Math.max(0,sq-sum*sum/r)*(1-r/(double)size)/(r*(r-1))));
                time("bfs_"+key,start);
            }
        }
    }
    UF state(int k,boolean onlyLocal){
        UF u=new UF();
        for(int i=k;i<m;i++)if(!onlyLocal||!shortcut[order[i]])u.add(order[i]);
        return u;
    }
    void bfs(SimpleGraph g,int source,boolean local,int[] dist,int[] queue){
        Arrays.fill(dist,-1);
        int tail=1;queue[0]=source;dist[source]=0;
        for(int i=0;i<tail;i++){
            int v=queue[i];
            for(int j=0;j<g.degree(v);j++){
                int e=g.edgeId(v,j),w=g.neighbor(v,j);
                if(dist[w]<0&&g.isEdgeActive(e)&&(!local||!shortcut[e])){
                    dist[w]=dist[v]+1;queue[tail++]=w;
                }
            }
        }
    }
    void matched(SimpleGraph g,UF pre,int a,long seed,int limit){
        long start=nanoTime();
        int root=pre.gcc(),num=(int)row.get("short_gcc_before"),left=(int)row.get("local_gcc_before");
        boolean feasible=left>=num;
        var rng=new SplittableRandom(~seed);
        UF removed=new UF(),alt=new UF();
        for(int j=a;j<m;j++){
            int e=order[j];
            boolean inside=pre.root(edges[e][0])==root;
            if(!inside||!shortcut[e])removed.add(e);
            if(!feasible)continue;
            if(inside&&!shortcut[e]&&rng.nextInt(left--)<num){num--;continue;}
            alt.add(e);
        }
        check(!feasible||num==0);
        row.put("G_short_gcc_removed",removed.G);
        row.put("D_short_gcc",(pre.G-removed.G)/(double)n);
        row.put("control_G",feasible?alt.G:"NA");
        row.put("P_after_random_lattice_removal",feasible?alt.G/(double)n:"NA");
        row.put("D_lattice",feasible?(pre.G-alt.G)/(double)n:"NA");
        time("control",start);
        start=nanoTime();
        int size=0,id=-1;
        for(int v=0;v<n;v++)if(pre.root(v)==root){
            int r=removed.root(v);
            if(-removed.p[r]>size){size=-removed.p[r];id=r;}
        }
        int[] vertices=new int[size];int t=0;
        for(int v=0;v<n;v++)if(removed.root(v)==id)vertices[t++]=v;
        check(t==size&&size>0);
        int count=size<2?0:Math.min(limit,size);
        row.put("V0_size",size);row.put("V0_fraction",size/(double)pre.G);
        row.put("paired_sources",count);
        row.put("ell_with","NA");row.put("ell_without","NA");row.put("R_length","NA");
        if(count==0){time("paired_seconds",start);return;}
        var sampleRng=new SplittableRandom(seed^0x2de63a10ba821c7dL);
        int[] with=new int[n],without=new int[n],queue=new int[n];
        double x=0,y=0,xx=0,yy=0,xy=0;
        for(int i=0;i<count;i++){
            int j=i+sampleRng.nextInt(size-i),s=vertices[j];
            vertices[j]=vertices[i];vertices[i]=s;
            bfs(g,s,false,with,queue);bfs(g,s,true,without,queue);
            long sx=0,sy=0;
            for(int v:vertices){
                check(with[v]>=0&&with[v]<=without[v]);
                sx+=with[v];sy+=without[v];
            }
            double u=sx/(double)(size-1),v=sy/(double)(size-1);
            x+=u;y+=v;xx+=u*u;yy+=v*v;xy+=u*v;
            int b=i+1;
            if(b==count||b==8||b==16||b==32||b==64){
                double ratio=x/y;
                double se=Math.sqrt(Math.max(0,xx-2*ratio*xy+ratio*ratio*yy)
                    *(1-b/(double)size)*b/(b-1)/y/y);
                row.put("R_"+b,1-ratio);row.put("R_se_"+b,se);time("paired_"+b,start);
            }
        }
        row.put("ell_with",x/count);row.put("ell_without",y/count);row.put("R_length",1-x/y);
        time("paired_seconds",start);
    }
    void observe(long seed,int samples,boolean control)throws IOException{
        long start=nanoTime();
        UF u=new UF();
        double[] s=new double[accepted+1];s[accepted]=u.S();
        int[] sizes=new int[accepted+1];sizes[accepted]=1;
        int best=-1,loss=-1;
        for(int i=accepted;i>0;i--){
            int post=u.G;
            for(int j=ends[i]-1;j>=ends[i-1];j--)u.add(order[j]);
            s[i-1]=u.S();
            sizes[i-1]=u.G;
            if(u.G-post>=loss){loss=u.G-post;best=i;}
        }
        int peak=0;
        for(int i=1;i<=accepted;i++)if(s[i]>s[peak])peak=i;
        row.put("S_max",s[peak]);row.put("r_at_S_max",ends[peak]/(double)m);
        try(var out=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(dir.resolve("curve.bin"))));
            var p=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(dir.resolve("P.bin"))))){
            int i=0;
            for(int j=0;j<=4096;j++){
                while(i<accepted&&ends[i+1]*4096L<=j*(long)m)i++;
                out.writeDouble(s[i]);
                p.writeDouble(sizes[i]/(double)n);
            }
        }
        int a=ends[best-1],b=ends[best];
        row.put("accepted_index",best);row.put("jump_path_length",b-a);
        row.put("r_before",a/(double)m);row.put("r_after",b/(double)m);
        row.put("delta_P_max",loss/(double)n);
        var pre=state(a,false);var post=state(b,false);
        check(pre.G-post.G==loss&&pre.S()==s[best-1]&&post.S()==s[best]);
        var g=new SimpleGraph(n,edges);
        for(int i=0;i<a;i++)check(g.removeEdge(order[i]));
        time("restore",start);
        start=nanoTime();
        snapshot(m,"initial",0,0,u);
        int b0=(int)row.get("short_initial");
        snapshot(m-a,"before",m-b0,b0,pre);
        snapshot(m-b,"after",m-b0,b0,post);
        int[] h=bins("jump");int used=0;
        for(int i=a;i<b;i++)if(shortcut[order[i]]){used++;h[distance(order[i])]++;}
        row.put("short_jump",used);row.put("local_jump",b-a-used);
        try(var out=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(dir.resolve("hist.bin"))))){
            for(int[] bins:hist.values())for(int x:bins)out.writeInt(x);
        }
        time("distance",start);
        start=nanoTime();
        int without=state(a,true).G;
        check(without<=pre.G);
        row.put("G_without",without);row.put("P_without",without/(double)n);
        row.put("D_short",(pre.G-without)/(double)n);row.put("D_relative",(pre.G-without)/(double)pre.G);
        time("ablation",start);
        if(samples>0)sample(g,pre,seed,samples,"before");
        if(control)matched(g,pre,a,seed,samples);
    }
    public static void main(String[] args)throws Exception{
        long start=nanoTime();
        var t=new Trial(Integer.parseInt(args[0]),Path.of(args[1]));
        long seed=Long.parseLong(args[2]);
        if(args.length==4)t.generate(Double.parseDouble(args[3]),seed);
        else{
            t.load(Path.of(args[3]));
            t.simulate(seed,Boolean.parseBoolean(args[5]));
            t.observe(seed,Integer.parseInt(args[4]),Boolean.parseBoolean(args[6]));
            t.time("elapsed_time",start);t.save();
        }
    }
}
