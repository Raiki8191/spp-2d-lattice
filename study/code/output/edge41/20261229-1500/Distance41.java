package spp;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.Arrays;
import java.util.SplittableRandom;
import java.util.StringJoiner;
import java.util.TreeSet;

/** Replays the sealed 38 model. Keep both sides of each crossing, without V0 or shell storage. */
public final class Distance41 extends Distance38 {
    private static final int[] TARGETS = {99,95,90,85,80,75,70,65,60,55,50};

    Distance41(int l, double q, long seed) { super(l,q,seed); }

    // BFS by layers. One addition for each vertex in a newly reached layer.
    // Markers distinguish sources without clearing n entries on every walk.
    private long sumDistances(int k, long samplingSeed) {
        var uf=state(k,false);
        check(uf.G==G[k]);
        build(k);
        long total=0;
        int marker=0;
        Arrays.fill(dist,0);
        for (int v:sample(members(uf),samplingSeed)) {
            marker++;
            dist[v]=marker;
            queue[0]=v;
            int head=0, tail=1, depth=0;
            while (head<tail) {
                int stop=tail;
                while (head<stop) {
                    int u=queue[head++];
                    for (int i=off[u];i<off[u+1];i++) {
                        int w=adj[i];
                        if (dist[w]!=marker) {
                            dist[w]=marker;
                            queue[tail++]=w;
                        }
                    }
                }
                total+=(long)(++depth)*(tail-stop);
            }
            check(tail==uf.G);
        }
        return total;
    }

    private void replay(int j, int reference, boolean initSaved, boolean jumpSaved) throws Exception {
        long st=System.nanoTime(), s=seed+10L*j+1;
        accepted=maxPath=0;
        simulate(s,false);
        observe();
        long replayNs=System.nanoTime()-st;
        TreeSet<Integer> sites=new TreeSet<>();
        sites.add(0);
        sites.add(best-1);
        sites.add((int)Math.round(450*m/1000.0));
        sites.add(reference);
        StringJoiner crossings=new StringJoiner(" ");
        int cursor=0;
        for (int target:TARGETS) {
            while (cursor<=m && G[cursor]*100L>=target*(long)n) cursor++;
            check(cursor<=m);
            crossings.add(Integer.toString(cursor));
            if (cursor>0) {
                sites.add(cursor-1);
                sites.add(cursor);
            }
        }
        System.out.println("BEGIN,"+best+","+G[best-1]+","+G[best]+","+S[best-1]+","+S[best]+","+
                ties+","+replayNs+","+crossings+","+requestDrop+","+jumpRequest+","+
                (best-ends[jumpRequest-1])+","+(ends[jumpRequest]-ends[jumpRequest-1]));
        long stream=new SplittableRandom(seed+10L*j+8).nextLong();
        for (int k:sites) {
            long bfsSeed=k==0 ? seed+99 : k==best-1 ? s+3 : stream^k;
            boolean saved=(k==0 && initSaved) || (k==best-1 && jumpSaved);
            long sum=saved ? -1L : sumDistances(k,bfsSeed);
            System.out.println(k+","+G[k]+","+bfsSeed+","+sum);
        }
        System.out.println("END,"+(System.nanoTime()-st)+","+Runtime.getRuntime().totalMemory());
        System.out.flush();
    }

    public static void main(String[] args) throws Exception {
        var in=new BufferedReader(new InputStreamReader(System.in));
        Distance41 w=null;
        int size=-1, u=-1;
        long previous=-1;
        for (String line;(line=in.readLine())!=null;) {
            String[] z=line.split(" ");
            int l=Integer.parseInt(z[0]), q=Integer.parseInt(z[1]), j=Integer.parseInt(z[3]);
            long seed=Long.parseLong(z[2]);
            check((l==64 || l==512) && q>=0 && q<=10000 && j>=0 && j<10);
            if (w==null || previous!=seed || size!=l || u!=q) {
                w=null;
                w=new Distance41(l,q/10000.,seed);
                size=l; u=q; previous=seed;
            }
            w.replay(j,Integer.parseInt(z[4]),z[5].equals("1"),z[6].equals("1"));
        }
    }
}
