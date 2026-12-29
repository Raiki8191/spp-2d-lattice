package spp;

import java.util.HashSet;
import java.util.Random;
import java.util.Set;
import java.util.random.RandomGenerator;

/** Sequential source-fixed rewiring of the original right/down edge list. */
public final class RewiredTorus {
    private RewiredTorus() {}

    public record Generated(SimpleGraph graph, boolean[] typeB, int[][] originalEdges,
                            double q, int decisions, int rewired, long graphSeed) {
        public Generated {
            typeB = typeB.clone();
            originalEdges = copy(originalEdges);
        }
        @Override public boolean[] typeB() { return typeB.clone(); }
        @Override public int[][] originalEdges() { return copy(originalEdges); }
        public double realizedFraction() { return (double) rewired / decisions; }
    }

    public static Generated generate(int L, double q, long graphSeed) {
        return generate(L, q, graphSeed, new Random(graphSeed));
    }

    static Generated generate(int L, double q, long graphSeed, RandomGenerator random) {
        // Deliberate small-trial guard. Large experiments require a separate review.
        if (L < 3 || L > 32 || !Double.isFinite(q) || q < 0 || q > 1 || random == null)
            throw new IllegalArgumentException("require 3 <= L <= 32 and 0 <= q <= 1");
        int n = L * L, m = 2 * n;
        int[][] original = new int[m][2];
        for (int v = 0; v < n; v++) {
            original[2 * v] = new int[] {v, (v / L) * L + (v % L + 1) % L};
            original[2 * v + 1] = new int[] {v, ((v / L + 1) % L) * L + v % L};
        }
        int[][] edges = copy(original);
        Set<Long> occupied = new HashSet<>();
        for (int[] edge : edges) if (!occupied.add(key(edge[0], edge[1])))
            throw new IllegalStateException("original torus has duplicate edges");
        boolean[] typeB = new boolean[m];
        int rewired = 0;
        for (int e = 0; e < m; e++) {
            // Exactly one independent Bernoulli decision for every ORIGINAL edge.
            if (random.nextDouble() >= q) continue;
            int source = original[e][0];
            if (!occupied.remove(key(source, original[e][1])))
                throw new IllegalStateException("original edge missing before its decision");
            int[] candidates = new int[n];
            int count = 0;
            for (int target = 0; target < n; target++) {
                if (target != source && !nearest(L, source, target)
                        && !occupied.contains(key(source, target))) candidates[count++] = target;
            }
            if (count == 0) throw new IllegalStateException("NO_ALLOWED_TARGET: L=" + L
                    + " q=" + q + " graphSeed=" + graphSeed + " originalEdge=" + e
                    + "; no retry, no skipped rewiring, no completed realization");
            int target = candidates[random.nextInt(count)];
            edges[e][1] = target;
            occupied.add(key(source, target));
            typeB[e] = true;
            rewired++;
        }
        return new Generated(new SimpleGraph(n, edges), typeB, original, q, m, rewired, graphSeed);
    }

    public static boolean nearest(int L, int u, int v) {
        int dr = Math.abs(u / L - v / L), dc = Math.abs(u % L - v % L);
        return Math.min(dr, L - dr) + Math.min(dc, L - dc) == 1;
    }
    private static long key(int u, int v) {
        return ((long) Math.min(u, v) << 32) | Integer.toUnsignedLong(Math.max(u, v));
    }
    private static int[][] copy(int[][] values) {
        int[][] result = new int[values.length][];
        for (int i = 0; i < values.length; i++) result[i] = values[i].clone();
        return result;
    }
}
