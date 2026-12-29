package spp;
import java.util.*;
import java.lang.management.*;
import static spp.Trial.check;
public class Micro {
 static volatile long sink;
 static void measure(String name,Runnable r){
    var mx=ManagementFactory.getThreadMXBean();
    for(int i=-3;i<9;i++){
        long cpu=mx.getCurrentThreadCpuTime(),t=System.nanoTime();
        for(int j=0;j<5;j++)r.run();
        long wall=System.nanoTime()-t,used=mx.getCurrentThreadCpuTime()-cpu;
        if(i>=0)System.out.println(name+","+i+","+wall/5+","+used/5+","+(Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory())+","+sink);
    }
 }
 public static void main(String[] args)throws Exception{
    var v=new Volume(16,.05,2700);v.simulate(2701,false);v.observe();
    boolean[][] g=new boolean[v.n][v.n];
    measure("forward",()->{
        for(var e:v.edges)g[e[0]][e[1]]=g[e[1]][e[0]]=true;
        for(int j=0;j<v.m;j++){
            var e=v.edges[v.order[j]];g[e[0]][e[1]]=g[e[1]][e[0]]=false;
            boolean[] seen=new boolean[v.n];int max=0;
            for(int i=0;i<v.n;i++)if(!seen[i]){
                int[] queue=new int[v.n];queue[0]=i;int end=1;seen[i]=true;
                for(int k=0;k<end;k++)for(int w=0;w<v.n;w++)if(!seen[w]&&g[queue[k]][w]){seen[w]=true;queue[end++]=w;}
                max=Math.max(max,end);
            }
            check(max==v.G[j+1]);sink=max;
        }
    });
    measure("UF",()->{v.observe();sink=v.best;});
    var a=new SimpleGraph(v.n,v.edges);
    for(int k:new int[]{256,128,64,0})measure(k==0?"matrix":"hist"+k,()->{
        int[][] mat=k==0?new int[v.n][v.n]:null;
        int[] d=new int[v.n],q=new int[v.n],hist=new int[v.n];
        for(int i=0;i<(k==0?v.n:k);i++){
            v.bfs(a,i,false,d,q);
            if(mat!=null)System.arraycopy(d,0,mat[i],0,d.length);
            else for(int x:d)hist[x]++;
        }
        if(mat!=null)for(int[] row:mat)for(int x:row)hist[x]++;
        sink=hist[5];
    });
    for(int i=0;i<v.best-1;i++)a.removeEdge(v.order[i]);
    var pairs=new MethodOne.Pairs(a);
    for(boolean fast:new boolean[]{false,true})measure(fast?"pairs":"naive",()->{
        var rng=new SplittableRandom(2727);var f=new ExactFinder(a);var r=new Random(2728);
        int n=0,t=0;
        while(n<500){
            long x=fast?pairs.orderedPair(rng.nextLong(pairs.cumulative[pairs.groups-1])):MethodOne.key(0,1);
            int u=fast?(int)(x>>>32):rng.nextInt(v.n),w=fast?(int)x:rng.nextInt(v.n);
            if(u==w)continue;t++;if(f.find(u,w,v.n,r).isPresent())n++;
        }
        sink=t;
    });
 }
}
