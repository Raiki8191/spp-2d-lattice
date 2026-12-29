package spp;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import static java.lang.System.nanoTime;
import static spp.Trial.check;

public class Probe {
    static class Net {
        int n,m,all,in;
        int[] vertices,ptr,to,queue,seen,shell;
        int token;
        Net(Edge e,boolean[] active){
            n=e.n;
            var u=e.new UF();
            for(int i=0;i<e.m;i++)if(active[i])u.add(i);
            int root=u.gcc();
            m=u.G;vertices=new int[m];ptr=new int[n+1];
            for(int i=0,a=0;i<n;i++)if(u.root(i)==root)vertices[a++]=i;
            for(int i=0;i<e.m;i++)if(active[i]){
                int a=e.edges[i][0],b=e.edges[i][1];ptr[a+1]++;ptr[b+1]++;
                if(e.shortcut[i]){all++;if(u.root(a)==root)in++;}
            }
            for(int i=1;i<=n;i++)ptr[i]+=ptr[i-1];
            to=new int[ptr[n]];int[] p=ptr.clone();
            for(int i=0;i<e.m;i++)if(active[i]){
                int a=e.edges[i][0],b=e.edges[i][1];to[p[a]++]=b;to[p[b]++]=a;
            }
            queue=new int[n];seen=new int[n];shell=new int[n];
        }
        int walk(int src){
            int d=0,end=1,head=0;
            queue[0]=src;seen[src]=++token;
            while(head<end){
                int stop=end;shell[d++]=end-head;
                while(head<stop){
                    int v=queue[head++];
                    for(int j=ptr[v];j<ptr[v+1];j++){
                        int w=to[j];
                        if(seen[w]!=token){seen[w]=token;queue[end++]=w;}
                    }
                }
            }
            return d;
        }
        void shuffle(long seed){
            var rng=new SplittableRandom(seed);
            for(int i=0;i<m;i++){
                int j=rng.nextInt(i,m),x=vertices[i];vertices[i]=vertices[j];vertices[j]=x;
            }
        }
        void measure(long seed,int limit,Path path)throws Exception{
            shuffle(seed);
            int count=Math.min(limit,m);long walkTime=0,agg=0,save=0;
            int[] check64=new int[n];int depth=0;
            try(var out=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(path,StandardOpenOption.CREATE_NEW),262144))){
                out.writeInt(m);out.writeInt(count);
                for(int i=0;i<count;i++){
                    long start=nanoTime();
                    int d=walk(vertices[i]);walkTime+=nanoTime()-start;
                    start=nanoTime();
                    int sum=0;for(int j=0;j<d;j++){sum+=shell[j];if(i<64)check64[j]+=shell[j];}
                    check(sum==m);depth=Math.max(depth,d);
                    agg+=nanoTime()-start;start=nanoTime();
                    out.writeInt(d);for(int j=0;j<d;j++)out.writeInt(shell[j]);
                    if(i+1==count||i+1==64||i+1==128||i+1==256||i+1==512||i+1==1024||i+1==2048||i+1==4096){
                        out.flush();save+=nanoTime()-start;
                        System.out.println("cost "+(i+1)+" "+walkTime+" "+agg+" "+save+" "+out.size());
                    }else save+=nanoTime()-start;
                }
            }
            long peak=java.lang.management.ManagementFactory.getMemoryPoolMXBeans().stream().mapToLong(p->p.getPeakUsage().getUsed()).sum();
            System.out.println("net "+m+" "+all+" "+in+" "+depth+" "+peak);
        }
    }
    static void control(Edge e,boolean[] active,long seed){
        Net orig=new Net(e,active);boolean[] member=new boolean[e.n];
        for(int i:orig.vertices)member[i]=true;
        int[] a=new int[e.m],b=new int[e.m];int x=0,y=0;
        for(int i=0;i<e.m;i++)if(active[i]&&member[e.edges[i][0]]){
            if(e.shortcut[i])a[x++]=i;else b[y++]=i;
        }
        for(int mode=0;mode<7;mode++){
            if(mode>=2&&x>y)break;
            boolean[] kept=active.clone();
            if(mode==1)for(int i=0;i<x;i++)kept[a[i]]=false;
            if(mode>=2){
                var rng=new SplittableRandom(seed+mode);int[] pick=b.clone();
                for(int i=0;i<x;i++){int j=rng.nextInt(i,y);kept[pick[j]]=false;pick[j]=pick[i];}
            }
            Net after=mode==0?orig:new Net(e,kept);
            // Report the new global GCC and the original GCC with unreachable targets retained.
            for(int type=0;type<2;type++){
                int[] list=(type==0?after:orig).vertices.clone();int count=Math.min(128,list.length);
                var rng=new SplittableRandom(seed);
                long[] h=new long[e.n];int max=0;
                for(int i=0;i<count;i++){
                    int j=rng.nextInt(i,list.length),v=list[j];list[j]=list[i];list[i]=v;
                    int d=after.walk(v);max=Math.max(d,max);
                    for(int k=0;k<d;k++)h[k]+=after.shell[k];
                }
                StringBuilder line=new StringBuilder("ctrl "+mode+" "+type+" "+list.length+" "+count+" "+x+" "+y);
                for(int k=0;k<max;k++)line.append(" ").append(h[k]);
                System.out.println(line);
            }
            if(x==0)break;
        }
    }
    public static void main(String[] s)throws Exception{
        int l=Integer.parseInt(s[0]);double q=Double.parseDouble(s[1]);long gs=Long.parseLong(s[2]),ps=Long.parseLong(s[3]);
        String mode=s[4];long start=nanoTime();
        var e=new Edge(l,q,gs);long gen=nanoTime()-start;long spp=0;
        boolean[] active=new boolean[e.m];Arrays.fill(active,true);int k=0;
        start=nanoTime();
        if(mode.equals("rep")||mode.equals("ctrl")||mode.equals("init")){
            try(var z=new ZipFile(s[5]);var in=new DataInputStream(new BufferedInputStream(z.getInputStream(z.getEntry("before.bin"))))){
                for(int i=0;i<e.m;i++){
                    check(in.readInt()==e.edges[i][0]&&in.readInt()==e.edges[i][1]&&in.readBoolean()==e.shortcut[i]);
                    boolean on=in.readBoolean();if(!mode.equals("init")&&!on){active[i]=false;k++;}
                }
                check(in.read()==-1);
            }
        }else{
            e.simulate(ps,false);spp=nanoTime()-start;start=nanoTime();
            e.observe();e.clock(ps+2,false);k=e.best-1;
            for(int i=0;i<k;i++)active[e.order[i]]=false;
            int j=e.jumpRequest;
            System.out.println("trial "+e.drop+" "+e.requestDrop+" "+e.G[k]+" "+e.G[k+1]+" "+e.S[k]+" "+e.S[k+1]+" "+e.accepted+" "+e.t[j]+" "+e.t[e.accepted]+" "+e.ties+" "+e.maxPath+" "+j+" "+(k+1-e.ends[j-1])+" "+(e.ends[j]-e.ends[j-1]));
        }
        long seed=Long.parseLong(s[7]);
        if(mode.equals("ctrl")){control(e,active,seed);return;}
        Net graph=new Net(e,active);
        System.out.println("info "+gen+" "+spp+" "+(nanoTime()-start)+" "+k+" "+e.row.get("rewired"));
        graph.measure(seed,Integer.parseInt(s[8]),Path.of(s[6]));
    }
}
