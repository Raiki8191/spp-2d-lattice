package spp;

import java.util.Arrays;
import java.util.Objects;
import java.util.random.RandomGenerator;

/**
 * Accepted-event sampler for C=1 or C=2 on an open square lattice.
 *
 * <p>There is one pool entry for each UNORDERED vertex pair at active distance at most C.
 * A pair with two shortest routes still has only one entry. If the pool contains M pairs,
 * an explicit uniform ordered OD trial succeeds with probability
 * q=2M/[N(N-1)]. Until success the graph is unchanged, so the number of trials (including
 * the success) is Geometric(q), independent of the conditional successful OD pair. Selecting
 * a pool entry uniformly and orienting it with a fair coin therefore gives the original
 * accepted-event law, including rejected-trial counts. The existing BigInteger path sampler
 * supplies the uniform shortest path. This changes the PRNG consumption order, so equality
 * in distribution does not imply equality of trajectories to the original engine at one seed.
 *
 * <p>Pool slots are the six possible geometric offsets with Manhattan distance 1 or 2:
 * right, down, two-right, two-down, down-right, down-left. A slot has key 6*first+offset.
 * Deleting edge {u,v} can only change eligibility of {u,v}, {u,w} for a neighbor w of v,
 * and {v,w} for a neighbor w of u. Rechecking these at most seven pairs per edge is enough.
 * Deletions cannot create a newly eligible pair. The pool and inverse positions use 48N bytes
 * plus array headers; no hash maps or per-pair objects are required.
 *
 * <p>The geometric inverse CDF uses double-precision log1p and a 53-bit uniform PRNG draw,
 * as standard finite-precision random sampling. q is calculated from the exact integer
 * eligible-pair count; no mean waiting time, approximate acceptance rate, or approximate
 * model dynamics is substituted. Floating-point/PRNG resolution remains a numerical limit.
 * The caller must not modify the graph between calls. The sampler is not thread-safe.
 */
public final class ExactLocalRequests {
    public record Event(long requestIncrement, int source, int target, ShortestPathResult path) {}

    private static final int OFFSETS = 6;
    private final SquareLattice graph;
    private final int budget;
    private final int side;
    private final int[] pool;
    private final int[] positions;
    private final RandomGenerator pairRandom;
    private final RandomGenerator pathRandom;
    private final RandomGenerator waitingRandom;
    private final ShortestPathFinder finder;
    private int count;

    public ExactLocalRequests(SquareLattice graph, int budget, RandomGenerator pairRandom,
            RandomGenerator pathRandom, RandomGenerator waitingRandom) {
        this.graph = Objects.requireNonNull(graph, "graph");
        if (budget != 1 && budget != 2) throw new IllegalArgumentException("only C=1 and C=2 are supported");
        if (graph.vertexCount() < 2) throw new IllegalArgumentException("at least two vertices required");
        this.budget = budget;
        this.side = graph.sideLength();
        this.pairRandom = Objects.requireNonNull(pairRandom, "pairRandom");
        this.pathRandom = Objects.requireNonNull(pathRandom, "pathRandom");
        this.waitingRandom = Objects.requireNonNull(waitingRandom, "waitingRandom");
        this.finder = new ShortestPathFinder(graph);
        int slots = Math.multiplyExact(OFFSETS, graph.vertexCount());
        this.pool = new int[slots];
        this.positions = new int[slots];
        Arrays.fill(positions, -1);
        for (int first = 0; first < graph.vertexCount(); first++) {
            for (int offset = 0; offset < (budget == 1 ? 2 : OFFSETS); offset++) {
                int second = secondEndpoint(first, offset);
                if (second >= 0 && eligible(first, second)) {
                    int slot = OFFSETS * first + offset;
                    positions[slot] = count;
                    pool[count++] = slot;
                }
            }
        }
    }

    public int eligiblePairs() { return count; }

    public double acceptanceProbability() {
        long n = graph.vertexCount();
        return (2.0 * count) / (n * (n - 1));
    }

    /** Pool membership, also useful for independent small-system validation. */
    public boolean containsPair(int first, int second) {
        int slot = slotFor(first, second);
        return slot >= 0 && positions[slot] >= 0;
    }

    /** Samples and deletes one entire accepted path; the increment includes all rejected trials. */
    public Event next() {
        if (count == 0) throw new IllegalStateException("no eligible request remains");
        long increment = geometric(acceptanceProbability(), waitingRandom);
        int slot = pool[pairRandom.nextInt(count)];
        int first = slot / OFFSETS;
        int second = secondEndpoint(first, slot % OFFSETS);
        int source = first, target = second;
        if (pairRandom.nextBoolean()) { source = second; target = first; }
        ShortestPathResult path = finder.find(source, target, budget, pathRandom)
                .orElseThrow(() -> new IllegalStateException("eligible-pair pool disagrees with active graph"));
        int current = source;
        for (int edge : path.edgeIds()) {
            int next = neighborAcross(current, edge);
            if (!graph.removeEdge(edge)) throw new IllegalStateException("selected inactive edge");
            refresh(current, next);
            for (int i = 0; i < graph.degree(next); i++) {
                int other = graph.neighbor(next, i);
                if (other != current) refresh(current, other);
            }
            for (int i = 0; i < graph.degree(current); i++) {
                int other = graph.neighbor(current, i);
                if (other != next) refresh(next, other);
            }
            current = next;
        }
        if (current != target) throw new IllegalStateException("path endpoint mismatch");
        return new Event(increment, source, target, path);
    }

    static long geometric(double probability, RandomGenerator random) {
        if (!(probability > 0.0 && probability <= 1.0)) throw new IllegalArgumentException("invalid geometric probability");
        if (probability == 1.0) return 1L;
        double failures = Math.floor(Math.log1p(-random.nextDouble()) / Math.log1p(-probability));
        if (!Double.isFinite(failures) || failures >= Long.MAX_VALUE)
            throw new ArithmeticException("geometric waiting time exceeds long range");
        return Math.addExact((long) failures, 1L);
    }

    private int neighborAcross(int vertex, int edge) {
        for (int i = 0; i < graph.degree(vertex); i++) {
            if (graph.edgeId(vertex, i) == edge) return graph.neighbor(vertex, i);
        }
        throw new IllegalStateException("path edge is not incident to current vertex");
    }

    private void refresh(int first, int second) {
        int slot = slotFor(first, second);
        if (slot < 0 || positions[slot] < 0 || eligible(first, second)) return;
        int position = positions[slot];
        int last = pool[--count];
        pool[position] = last;
        positions[last] = position;
        positions[slot] = -1;
    }

    private boolean eligible(int first, int second) {
        if (activeEdge(first, second)) return true;
        if (budget == 1) return false;
        for (int i = 0; i < graph.degree(first); i++) {
            if (graph.isEdgeActive(graph.edgeId(first, i))
                    && activeEdge(graph.neighbor(first, i), second)) return true;
        }
        return false;
    }

    private boolean activeEdge(int first, int second) {
        for (int i = 0; i < graph.degree(first); i++) {
            if (graph.neighbor(first, i) == second) return graph.isEdgeActive(graph.edgeId(first, i));
        }
        return false;
    }

    private int slotFor(int first, int second) {
        if (first < 0 || second < 0 || first >= graph.vertexCount() || second >= graph.vertexCount() || first == second) return -1;
        if (first > second) { int temporary = first; first = second; second = temporary; }
        int dr = second / side - first / side;
        int dc = second % side - first % side;
        int offset = dr == 0 && dc == 1 ? 0 : dr == 1 && dc == 0 ? 1
                : dr == 0 && dc == 2 ? 2 : dr == 2 && dc == 0 ? 3
                : dr == 1 && dc == 1 ? 4 : dr == 1 && dc == -1 ? 5 : -1;
        return offset < 0 || (budget == 1 && offset > 1) ? -1 : OFFSETS * first + offset;
    }

    private int secondEndpoint(int first, int offset) {
        int row = first / side, column = first % side;
        return switch (offset) {
            case 0 -> column + 1 < side ? first + 1 : -1;
            case 1 -> row + 1 < side ? first + side : -1;
            case 2 -> column + 2 < side ? first + 2 : -1;
            case 3 -> row + 2 < side ? first + 2 * side : -1;
            case 4 -> row + 1 < side && column + 1 < side ? first + side + 1 : -1;
            case 5 -> row + 1 < side && column > 0 ? first + side - 1 : -1;
            default -> throw new IllegalArgumentException("invalid offset");
        };
    }
}
