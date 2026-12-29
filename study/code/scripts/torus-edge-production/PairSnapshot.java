package spp;
import java.util.SplittableRandom;

final class PairSnapshot {
    final int[] vertices, ends;
    final long[] cumulative;
    int groups;
    PairSnapshot(SquareLattice g) {
        int N=g.vertexCount();
        vertices=new int[N]; ends=new int[N]; cumulative=new long[N];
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
    long draw(SplittableRandom rng){
        long draw=rng.nextLong(cumulative[groups-1]);
        int lo=0,hi=groups-1;
        while(lo<hi){
            int mid=(lo+hi)>>>1;
            if(cumulative[mid]>draw) hi=mid; else lo=mid+1;
        }
        long offset=draw-(lo==0?0:cumulative[lo-1]);
        int begin=lo==0?0:ends[lo-1], width=ends[lo]-begin-1;
        int a=(int)(offset/width), b=(int)(offset%width);
        return ((long)vertices[begin+a]<<32) | vertices[begin+b+(b>=a?1:0)];
    }
}

