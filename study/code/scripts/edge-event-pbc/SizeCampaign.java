package spp;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

/** L=256 production. Pair proposals omit only pairs guaranteed to be rejected. */
public class SizeCampaign {
    static final int L=Integer.getInteger("side"), N=L*L, M=2*N;
    static final int[] BUDGETS={1,2,3,N};
    static final Path ROOT=Path.of("app/out/pbc/edge-event-extension-20261126/L="+L+"");
    static final String HEADER="boundary,q,L,N,M,C,run,seed,pair_seed,path_seed,j,P_minus,S_minus,r_minus,delta_P_max,removed,final_largest,loss,accepted,elapsed_seconds\n";

    // Uniform over ordered distinct pairs within components of the snapshot.
    // Later deletions only shrink components, so this support contains every acceptable pair.
    static class Pairs {
        final int[] vertices=new int[N], ends=new int[N];
        final long[] cumulative=new long[N];
        int groups;
        Pairs(SquareLattice g) {
            boolean[] seen=new boolean[N]; int end=0; long sum=0;
            for(int start=0;start<N;start++) {
                if(seen[start]) continue;
                int begin=end;
                seen[start]=true; vertices[end++]=start;
                for(int i=begin;i<end;i++){
                    int v=vertices[i];
                    for(int d=0;d<4;d++){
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
            long draw=rng.nextLong(cumulative[groups-1]);
            int lo=0,hi=groups-1;
            while(lo<hi){
                int mid=(lo+hi)>>>1;
                if(cumulative[mid]>draw) hi=mid; else lo=mid+1;
            }
            long offset=draw-(lo==0?0:cumulative[lo-1]);
            int begin=lo==0?0:ends[lo-1], width=ends[lo]-begin-1;
            int a=(int)(offset/width), b=(int)(offset%width);
            sim.processRequest(vertices[begin+a],vertices[begin+b+(b>=a?1:0)]);
        }
    }

    static void run(int condition,int run) throws Exception {
        int c=BUDGETS[condition];
        Path parent=ROOT.resolve("C="+c);
        Files.createDirectories(parent);
        Path dest=parent.resolve("run-%03d".formatted(run));
        if(Files.isDirectory(dest)){
            if(!Files.isRegularFile(dest.resolve("result.csv")) || !Files.isRegularFile(dest.resolve("paths.bin")))
                throw new IOException("incomplete published run "+dest);
            return;
        }
        long start=System.nanoTime(),seed=SeedUtils.runSeed(202611270000L+L*1000L,condition*100+run);
        long ps=SeedUtils.pairSeed(seed),hs=SeedUtils.pathSeed(seed);
        var rng=new SplittableRandom(ps);
        var g=new SquareLattice(L,BoundaryCondition.PERIODIC);
        var history=new ArrayList<FragmentationAnalysis.Removal>();
        var sim=new SPPSimulator(g,c,new Random(ps),new Random(hs),
            (t,u,v,p)->history.add(new FragmentationAnalysis.Removal(t,u,v,p.edgeIds())));
        var offsets=new ArrayList<int[]>();
        if(c<N){
            for(int dx=-c;dx<=c;dx++) for(int dy=-c;dy<=c;dy++)
                if(Math.abs(dx)+Math.abs(dy)<=c && (dx!=0 || dy!=0)) offsets.add(new int[]{dx,dy});
        }
        Pairs pairs=null;
        int nextSnapshot=0, nextCheck=c==N?M/2:3*M/5;
        while(true){
            if(c==N){
                if(g.removedEdgeCount()>=nextSnapshot){
                    pairs=new Pairs(g); nextSnapshot=g.removedEdgeCount()+1024;
                }
                pairs.request(sim,rng);
            }else{
                int u=rng.nextInt(N);
                int[] d=offsets.get(rng.nextInt(offsets.size()));
                int v=Math.floorMod(u/L+d[0],L)*L+Math.floorMod(u%L+d[1],L);
                sim.processRequest(u,v);
            }
            int k=g.removedEdgeCount();
            if(k<nextCheck) continue;
            var analysis=FragmentationAnalysis.analyze(g,history);
            var ev=analysis.edgeEvent(); int j=ev.afterEdgeIndex();
            var before=analysis.state(j-1);
            int loss=before.largestClusterSize()-analysis.state(j).largestClusterSize();
            int last=analysis.state(k).largestClusterSize();
            // One edge can split at most one component into two. Its loss is <= floor(last/2).
            // Equality is sufficient because a later tied event cannot replace the earliest.
            if(loss>=last/2 || k==M){
                Path temp=Files.createTempDirectory(parent,"partial-"+run+"-");
                try(var out=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(temp.resolve("paths.bin"))))){
                    for(var rem:history){
                        int[] ids=rem.edgeIds(); out.writeInt(rem.source()); out.writeInt(rem.target());
                        out.writeInt(ids.length); for(int id:ids) out.writeInt(id);
                    }
                }
                double seconds=(System.nanoTime()-start)*1e-9;
                String row=String.join(",","PBC","0",""+L,""+N,""+M,""+c,""+run,""+seed,""+ps,""+hs,""+j,
                    ""+before.P(N),""+before.meanClusterSize(),""+((j-1.)/M),""+((double)loss/N),
                    ""+k,""+last,""+loss,""+history.size(),""+seconds);
                Files.writeString(temp.resolve("result.csv"),HEADER+row+"\n",StandardOpenOption.CREATE_NEW);
                Files.move(temp,dest,StandardCopyOption.ATOMIC_MOVE);
                System.out.println(c+" "+run+" "+seconds);return;
            }
            nextCheck=Math.min(M,k+4096);
        }
    }
    public static void main(String[] args) throws Exception {
        var pool=Executors.newFixedThreadPool(Integer.getInteger("workers",3));
        var jobs=new ArrayList<Future<?>>();
        try{
            for(int r=0;r<100;r++) for(int b=0;b<4;b++){
                if ((L==64 && b!=2) || (args.length>0 && (r!=0 || b!=Integer.parseInt(args[0])))) continue; int i=r,k=b;
                jobs.add(pool.submit(()->{run(k,i);return null;}));
            }
            for(var job:jobs) job.get();
        }finally{pool.shutdownNow();}
    }
}

