package spp;

import java.util.*;

/** Minimal in-memory run. Uses the measured model directly; no campaign files or jobs. */
public final class Lab {
    private static void check(boolean b) { if (!b) throw new AssertionError(); }

    // Rebuild the active graph and scan components directly, independently of the UF state.
    private static void compare(Edge z) {
        SimpleGraph g = new SimpleGraph(z.n, z.edges);
        for (int k = 0; k <= z.m; k++) {
            boolean[] seen = new boolean[z.n];
            int[] queue = new int[z.n];
            int largest = 0;
            long sum = 0;
            for (int v = 0; v < z.n; v++) if (!seen[v]) {
                seen[v] = true;
                queue[0] = v;
                int tail = 1;
                for (int i = 0; i < tail; i++) {
                    int a = queue[i];
                    for (int j = 0; j < g.degree(a); j++) {
                        int b = g.neighbor(a,j);
                        if (g.isEdgeActive(g.edgeId(a,j)) && !seen[b]) {
                            seen[b] = true;
                            queue[tail++] = b;
                        }
                    }
                }
                sum += (long)tail * tail;
                largest = Math.max(largest, tail);
            }
            double susceptibility = largest == z.n ? 0 : (sum - largest * largest)/(double)(z.n-largest);
            check(z.G[k] == largest && z.S[k] == susceptibility);
            if (k < z.m) check(g.removeEdge(z.order[k]));
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 4) throw new IllegalArgumentException("L q seed histories");
        int l = args.length>0 ? Integer.parseInt(args[0]) : 4;
        double q = args.length>1 ? Double.parseDouble(args[1]) : 0.05;
        long seed = args.length>2 ? Long.parseLong(args[2]) : 29402;
        int reps = args.length>3 ? Integer.parseInt(args[3]) : 1;
        if (l<3 || l>12 || !(q>=0 && q<=1) || reps<1 || reps>10)
            throw new IllegalArgumentException("Only 3..12, 0..1 and 1..10 histories.");
        int n=l*l;
        var initial = FragmentationAnalysis.edges(new SquareLattice(l));
        System.out.printf("L=%d N=C=%d E=%d q=%s graph_seed=%d%n",l,n,2*n,q,seed);
        for (int r=0;r<reps;r++) {
            Edge z=new Edge(l,q,seed);
            if (r==0) for(int e=0;e<z.m;e++) {
                System.out.printf("edge[%d] %d--%d -> %d--%d%s%n",e,initial[e][0],initial[e][1],
                    z.edges[e][0],z.edges[e][1],z.shortcut[e]?" *":"");
            }
            long s=seed+10L*r+1;
            z.simulate(s,false);
            z.observe();
            z.clock(s+2,false);
            compare(z);
            int k=z.best;
            check(z.ends[z.accepted]==z.m && z.G[k-1]-z.G[k]==z.drop);
            for (int i=1;i<=z.accepted;i++) {
                int a=z.ends[i-1],b=z.ends[i];
                System.out.printf("request %d, t=%d, edges=%s, G=%d -> %d%n",
                    i,z.t[i],Arrays.toString(Arrays.copyOfRange(z.order,a,b)),z.G[a],z.G[b]);
            }
            System.out.printf(Locale.ROOT,"result,%d,%d,%d,%.9f,%.9f,%.9f,%.9f,%.9f,%.9f%n",
                r,k,z.ties,z.G[k-1]/(double)n,z.G[k]/(double)n,z.S[k-1],z.S[k],z.drop/(double)n,z.requestDrop/(double)n);
        }
    }
}
