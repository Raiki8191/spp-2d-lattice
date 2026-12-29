package spp;

import java.util.Arrays;

/** Reverse one forward-ordered deletion prefix on a square torus. */
final class TorusReplay {
    record Event(int j, int edgeId, int loss, int before, long squares, int last) {
        boolean certified() { return loss >= last / 2; }
        double susceptibility(int n) {
            return before == n ? Double.NaN : (squares - (long)before * before) / (double)(n - before);
        }
    }

    final int side, n;
    final int[] parent;
    int largest;
    long squares;

    TorusReplay(int side) {
        this.side = side;
        this.n = side * side;
        parent = new int[n];
    }

    int end(int id) {
        int u = id % n;
        return id < n ? (u / side) * side + (u % side + 1) % side : (u + side) % n;
    }

    int root(int v) {
        while (parent[v] >= 0) {
            if (parent[parent[v]] >= 0) parent[v] = parent[parent[v]];
            v = parent[v];
        }
        return v;
    }

    void add(int id) {
        int a = root(id % n), b = root(end(id));
        if (a == b) return;
        if (parent[a] > parent[b]) { int swap = a; a = b; b = swap; }
        squares += 2L * parent[a] * parent[b];
        parent[a] += parent[b];
        parent[b] = a;
        largest = Math.max(largest, -parent[a]);
    }

    Event analyze(SquareLattice graph, int[] order, int k) {
        Arrays.fill(parent, -1);
        largest = 1;
        squares = n;
        for (int e = 0; e < 2*n; e++) if (graph.isEdgeActive(e)) add(e);
        int last = largest, best = -1, j = 0, before = 0;
        long bestSquares = 0;
        for (int i = k-1; i >= 0; i--) {
            int after = largest;
            add(order[i]);
            if (largest - after >= best) { // Reverse scan: replace ties by the earlier deletion.
                best = largest - after;
                j = i+1;
                before = largest;
                bestSquares = squares;
            }
        }
        if (j == 0 || largest != n) throw new IllegalStateException("incomplete reconstruction");
        return new Event(j, order[j-1], best, before, bestSquares, last);
    }
}
