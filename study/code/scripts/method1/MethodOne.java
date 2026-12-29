package spp;
import java.util.*;
import java.io.*;
import java.nio.file.*;

public class MethodOne {
    record Initial(SimpleGraph graph,int selected) {}
    static long key(int u,int v){return ((long)Math.min(u,v)<<32)|Math.max(u,v);}
    static Initial generate(int L,double q,SplittableRandom rng){
        if(q<0 || q>1 || !Double.isFinite(q))throw new IllegalArgumentException();
        var edges=FragmentationAnalysis.edges(new SquareLattice(L));
        var used=new HashSet<Long>(); int[] holes=new int[edges.length];int k=0,n=L*L;
        for(int i=0;i<edges.length;i++){
            if(rng.nextDouble()<q)holes[k++]=i;
            else used.add(key(edges[i][0],edges[i][1]));
        }
        for(int i=0;i<k;i++){
            int u,v;
            do{u=rng.nextInt(n);v=rng.nextInt(n);}while(u==v || !used.add(key(u,v)));
            edges[holes[i]][0]=u;edges[holes[i]][1]=v;
        }
        if(used.size()!=2*n)throw new AssertionError();
        return new Initial(new SimpleGraph(n,edges),k);
    }
    // One entry per ordered pair in the original graph's radius-C ball.
    static class Local {
        int[] targets=new int[1024],ends; int count;
        Local(SimpleGraph g,int c){
            int n=g.vertexCount();ends=new int[n];int[] seen=new int[n],queue=new int[n];
            for(int u=0;u<n;u++){
                int head=0,tail=1;queue[0]=u;seen[u]=u+1;
                for(int depth=0;depth<c;depth++){
                    int stop=tail;
                    while(head<stop){
                        int v=queue[head++];
                        for(int i=0;i<g.degree(v);i++){
                            int w=g.neighbor(v,i);
                            if(seen[w]!=u+1){
                                seen[w]=u+1;queue[tail++]=w;
                                if(count==targets.length)targets=Arrays.copyOf(targets,2*count);
                                targets[count++]=w;
                            }
                        }
                    }
                }
                ends[u]=count;
            }
        }
        int source(int draw){
            int lo=0,hi=ends.length-1;
            while(lo<hi){int mid=(lo+hi)>>>1;if(ends[mid]>draw)hi=mid;else lo=mid+1;}
            return lo;
        }
    }
    static class Pairs {
        int[] vertices, ends;
        long[] cumulative;
        int groups;
        Pairs(SimpleGraph g) { int N=g.vertexCount(); vertices=new int[N];ends=new int[N];cumulative=new long[N];
            boolean[] seen=new boolean[N]; int end=0; long sum=0;
            for(int start=0;start<N;start++) {
                if(seen[start]) continue;
                int begin=end;
                seen[start]=true; vertices[end++]=start;
                for(int i=begin;i<end;i++){
                    int v=vertices[i];
                    for(int d=0;d<g.degree(v);d++){
                        int u=g.neighbor(v,d);
                        if(!seen[u] && g.isEdgeActive(g.edgeId(v,d))){
                            seen[u]=true; vertices[end++]=u;
                        }
                    }
                }
                int size=end-begin;
                sum+=(long)size*(size-1);
                ends[groups]=end; cumulative[groups++]=sum;
            }
        }
        void request(SPPSimulator sim, SplittableRandom rng){
            long pair=orderedPair(rng.nextLong(cumulative[groups-1])); sim.processRequest((int)(pair>>>32),(int)pair);
        }
        long orderedPair(long draw){
            int lo=0,hi=groups-1;
            while(lo<hi){
                int mid=(lo+hi)>>>1;
                if(cumulative[mid]>draw) hi=mid; else lo=mid+1;
            }
            long offset=draw-(lo==0?0:cumulative[lo-1]);
            int begin=lo==0?0:ends[lo-1], width=ends[lo]-begin-1;
            int a=(int)(offset/width), b=(int)(offset%width);
            return ((long)vertices[begin+a]<<32)|vertices[begin+b+(b>=a?1:0)];
        }
    }


    public static void main(String[] args)throws Exception{
        long start=System.nanoTime();
        int L=Integer.parseInt(args[0]),n=L*L,m=2*n,c=Integer.parseInt(args[2]);
        double q=Double.parseDouble(args[1]); long seed=Long.parseLong(args[3]);
        Path dir=Path.of(args[4]);Files.createDirectory(dir);
        var rng=new SplittableRandom(seed);
        var init=generate(L,q,rng.split());var g=init.graph();
        var history=new ArrayList<FragmentationAnalysis.Removal>();
        var sim=new SPPSimulator(g,c,new Random(rng.nextLong()),new Random(rng.nextLong()),
            (t,u,v,p)->history.add(new FragmentationAnalysis.Removal(t,u,v,p.edgeIds())));
        Local local=c<n?new Local(g,c):null;Pairs pairs=null;int next=0,check=m*3/4;
        int short0=0;boolean[] shortcut=new boolean[m];
        try(var w=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(dir.resolve("edges.bin"))))){
            for(int e=0;e<m;e++){
                int u=g.edgeSource(e),v=g.edgeTarget(e);w.writeInt(u);w.writeInt(v);
                shortcut[e]=!RewiredTorus.nearest(L,u,v);if(shortcut[e])short0++;
            }
        }
        while(true){
            if(local!=null){
                int draw=rng.nextInt(local.count);sim.processRequest(local.source(draw),local.targets[draw]);
            }else{
                if(g.removedEdgeCount()>=next){pairs=new Pairs(g);next=g.removedEdgeCount()+Math.max(32,m/128);}
                pairs.request(sim,rng);
            }
            int k=g.removedEdgeCount();if(k<check)continue;
            var a=FragmentationAnalysis.analyze(g,history);var ev=a.edgeEvent();
            int before=ev.beforeEdgeIndex();var state=a.state(before);
            int loss=state.largestClusterSize()-a.state(before+1).largestClusterSize();
            if(loss<a.state(k).largestClusterSize()/2){check=Math.min(m,k+Math.max(32,m/32));continue;}
            int removed=0,shortGone=0,shortBefore=0;
            try(var w=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(dir.resolve("paths.bin"))))){
                for(var r:history){int[] ids=r.edgeIds();w.writeInt(r.source());w.writeInt(r.target());w.writeInt(ids.length);
                    for(int e:ids){w.writeInt(e);if(shortcut[e])shortGone++;if(++removed==before)shortBefore=shortGone;}
                }
            }
            Files.writeString(dir.resolve("result.csv"),"L,N,M,q,C,seed,selected,shortcuts,j,P_minus,S_minus,r_minus,delta_P_max,local_survival,shortcut_survival,observed_edges,seconds\n"+
                String.join(",",""+L,""+n,""+m,""+q,""+c,""+seed,""+init.selected(),""+short0,""+(before+1),""+state.P(n),""+state.meanClusterSize(),""+(before/(double)m),""+(loss/(double)n),
                    ""+(1-(before-shortBefore)/(double)(m-short0)),""+(1-shortBefore/(double)short0),""+k,""+((System.nanoTime()-start)*1e-9))+"\n");
            break;
        }
    }
}

