package spp;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/** Standalone scientific checks; runs only tiny lattices and writes no research data. */
public final class ExactLocalRequestsCheck {
    private static int membershipComparisons;
    private static int acceptedUpdates;

    private ExactLocalRequestsCheck() {}

    public static void main(String[] args) {
        long start = System.nanoTime();
        for (int mask = 0; mask < 16; mask++) {
            for (int budget = 1; budget <= 2; budget++) validateDeletionSequence(2, mask, budget);
        }
        Random masks = new Random(0x2048c2L);
        for (int sample = 0; sample < 512; sample++) {
            int mask = masks.nextInt(1 << 12);
            for (int budget = 1; budget <= 2; budget++) validateDeletionSequence(3, mask, budget);
        }
        validateFrozenDistribution(1, 30000);
        validateFrozenDistribution(2, 30000);
        validatePathDistribution(48000);
        validateDeterminism();
        validateGeometricLimits();
        System.out.printf("PASS ExactLocalRequestsCheck memberships=%d accepted_updates=%d statistical_trials=%d elapsed_ms=%d%n",
                membershipComparisons, acceptedUpdates, 2 * 30000 + 48000,
                (System.nanoTime() - start) / 1000000);
    }

    private static void validateDeletionSequence(int side, int mask, int budget) {
        SquareLattice graph = lattice(side, mask);
        ExactLocalRequests sampler = sampler(graph, budget, mask * 31L + budget);
        while (true) {
            checkPool(graph, budget, sampler);
            if (sampler.eligiblePairs() == 0) break;
            Reference before = new Reference(graph);
            int removedBefore = graph.removedEdgeCount();
            ExactLocalRequests.Event event = sampler.next();
            require(event.requestIncrement() >= 1, "nonpositive geometric wait");
            require(event.source() != event.target(), "identical endpoints");
            int distance = before.distance(event.source(), event.target());
            require(distance >= 1 && distance <= budget && distance == event.path().distance(), "wrong shortest path distance");
            int current = event.source();
            for (int edge : event.path().edgeIds()) {
                require(before.active[edge], "path used inactive edge");
                int next = before.other(edge, current);
                require(next >= 0 && !graph.isEdgeActive(edge), "invalid/deletion path edge");
                current = next;
            }
            require(current == event.target(), "wrong path target");
            require(graph.removedEdgeCount() - removedBefore == event.path().distance(), "wrong removed count");
            acceptedUpdates++;
        }
        require(graph.remainingEdgeCount() == 0, "eligible pool exhausted before all active edges");
    }

    private static void checkPool(SquareLattice graph, int budget, ExactLocalRequests sampler) {
        Reference reference = new Reference(graph);
        int count = 0;
        for (int first = 0; first < graph.vertexCount(); first++) {
            for (int second = first + 1; second < graph.vertexCount(); second++) {
                int distance = reference.distance(first, second);
                boolean expected = distance >= 1 && distance <= budget;
                require(expected == sampler.containsPair(first, second), "eligible-pair mismatch");
                require(expected == sampler.containsPair(second, first), "orientation mismatch");
                if (expected) count++;
                membershipComparisons++;
            }
        }
        require(count == sampler.eligiblePairs(), "pool size mismatch");
        double expected = 2.0 * count / ((long) graph.vertexCount() * (graph.vertexCount() - 1));
        require(Double.compare(expected, sampler.acceptanceProbability()) == 0, "acceptance rate mismatch");
        if (budget == 1) require(count == graph.remainingEdgeCount(), "C1 must have one pair per active edge");
    }

    /** Compare both engines against the analytically known frozen-state OD and waiting laws. */
    private static void validateFrozenDistribution(int budget, int trials) {
        int side = 3, mask = (1 << 12) - 1;
        int n = side * side;
        int pairCount = budget == 1 ? 12 : 26;
        double q = 2.0 * pairCount / (n * (n - 1));
        long[] acceleratedPairs = new long[n * n], originalPairs = new long[n * n];
        long[] acceleratedWaits = new long[6], originalWaits = new long[6];
        long acceleratedSum = 0, originalSum = 0;
        long orientations = 0;
        Random seeds = new Random(0x5eed0000L + budget);
        for (int trial = 0; trial < trials; trial++) {
            ExactLocalRequests.Event accelerated = sampler(lattice(side, mask), budget, seeds.nextLong()).next();
            int low = Math.min(accelerated.source(), accelerated.target());
            int high = Math.max(accelerated.source(), accelerated.target());
            acceleratedPairs[low * n + high]++;
            acceleratedWaits[(int) Math.min(5, accelerated.requestIncrement() - 1)]++;
            acceleratedSum += accelerated.requestIncrement();
            if (accelerated.source() < accelerated.target()) orientations++;

            SquareLattice baselineGraph = lattice(side, mask);
            SPPSimulator baseline = new SPPSimulator(baselineGraph, budget, new Random(seeds.nextLong()), new Random(seeds.nextLong()));
            SPPStepResult event;
            do { event = baseline.step(); } while (!event.accepted());
            low = Math.min(event.source(), event.target()); high = Math.max(event.source(), event.target());
            originalPairs[low * n + high]++;
            originalWaits[(int) Math.min(5, event.step() - 1)]++;
            originalSum += event.step();
        }
        Reference reference = new Reference(lattice(side, mask));
        for (int first = 0; first < n; first++) for (int second = first + 1; second < n; second++) {
            int d = reference.distance(first, second);
            double probability = d <= budget ? 1.0 / pairCount : 0;
            checkBin(acceleratedPairs[first * n + second], trials, probability, "accelerated uniform OD");
            checkBin(originalPairs[first * n + second], trials, probability, "original uniform OD");
        }
        for (int k = 0; k < 6; k++) {
            double probability = k == 5 ? Math.pow(1 - q, 5) : Math.pow(1 - q, k) * q;
            checkBin(acceleratedWaits[k], trials, probability, "accelerated geometric wait");
            checkBin(originalWaits[k], trials, probability, "original geometric wait");
        }
        checkBin(orientations, trials, 0.5, "uniform orientation");
        double standardError = Math.sqrt((1 - q) / (q * q * trials));
        require(Math.abs((double) acceleratedSum / trials - 1 / q) < 7 * standardError + .001, "accelerated wait mean");
        require(Math.abs((double) originalSum / trials - 1 / q) < 7 * standardError + .001, "original wait mean");
        System.out.printf("PASS frozen_distribution C=%d trials=%d q=%.12f theoretical_mean=%.9f accelerated_mean=%.9f original_mean=%.9f%n",
                budget, trials, q, 1 / q, (double) acceleratedSum / trials, (double) originalSum / trials);
    }

    /** On L2,C2, adjacent pairs have one route and opposite corners have two equal routes. */
    private static void validatePathDistribution(int trials) {
        Reference reference = new Reference(lattice(2, 15));
        Map<String, Double> expected = new HashMap<>();
        for (int source = 0; source < 4; source++) for (int target = source + 1; target < 4; target++) {
            List<int[]> paths = reference.shortestPaths(source, target);
            for (int[] edges : paths) expected.put(pathKey(source, target, edges), 1.0 / (6 * paths.size()));
        }
        Map<String, Integer> acceleratedCounts = new HashMap<>(), originalCounts = new HashMap<>();
        Random seeds = new Random(0xabcdeL);
        for (int trial = 0; trial < trials; trial++) {
            ExactLocalRequests.Event accelerated = sampler(lattice(2, 15), 2, seeds.nextLong()).next();
            require(accelerated.requestIncrement() == 1, "fully eligible L2 C2 must have q=1");
            acceleratedCounts.merge(pathKey(accelerated.source(), accelerated.target(), accelerated.path().edgeIds()), 1, Integer::sum);
            ShortestPathResult[] captured = new ShortestPathResult[1];
            SPPSimulator baseline = new SPPSimulator(lattice(2, 15), 2, new Random(seeds.nextLong()), new Random(seeds.nextLong()),
                    (step, source, target, path) -> captured[0] = path);
            SPPStepResult event = baseline.step();
            require(event.accepted(), "L2 C2 original request must succeed");
            originalCounts.merge(pathKey(event.source(), event.target(), captured[0].edgeIds()), 1, Integer::sum);
        }
        require(acceleratedCounts.keySet().equals(expected.keySet()), "accelerated unexpected path");
        require(originalCounts.keySet().equals(expected.keySet()), "original unexpected path");
        for (var entry : expected.entrySet()) {
            checkBin(acceleratedCounts.get(entry.getKey()), trials, entry.getValue(), "accelerated uniform shortest path");
            checkBin(originalCounts.get(entry.getKey()), trials, entry.getValue(), "original uniform shortest path");
        }
        System.out.printf("PASS conditional_path_distribution trials=%d distinct_unordered_paths=%d%n", trials, expected.size());
    }

    private static void validateDeterminism() {
        for (int budget = 1; budget <= 2; budget++) {
            ExactLocalRequests first = sampler(lattice(3, 4095), budget, 12345L);
            ExactLocalRequests second = sampler(lattice(3, 4095), budget, 12345L);
            while (first.eligiblePairs() > 0) {
                ExactLocalRequests.Event a = first.next(), b = second.next();
                require(a.requestIncrement() == b.requestIncrement() && a.source() == b.source() && a.target() == b.target()
                        && Arrays.equals(a.path().edgeIds(), b.path().edgeIds()), "fixed seed changed trajectory");
            }
            require(second.eligiblePairs() == 0, "fixed-seed pool mismatch");
        }
    }

    private static void validateGeometricLimits() {
        require(ExactLocalRequests.geometric(1, new Random(4)) == 1, "q1 wait");
        boolean thrown = false;
        try { ExactLocalRequests.geometric(0, new Random(4)); } catch (IllegalArgumentException expected) { thrown = true; }
        require(thrown, "q0 must be rejected");
        require(ExactLocalRequests.geometric(1e-12, new Random(42)) >= 1, "small-q wait");
    }

    private static String pathKey(int source, int target, int[] edges) {
        if (source > target) {
            int temporary = source; source = target; target = temporary;
            edges = edges.clone();
            for (int i = 0; i < edges.length / 2; i++) {
                temporary = edges[i]; edges[i] = edges[edges.length - 1 - i]; edges[edges.length - 1 - i] = temporary;
            }
        }
        return source + ":" + target + ":" + Arrays.toString(edges);
    }

    private static ExactLocalRequests sampler(SquareLattice graph, int budget, long seed) {
        return new ExactLocalRequests(graph, budget, new Random(SeedUtils.pairSeed(seed)), new Random(SeedUtils.pathSeed(seed)),
                new Random(SeedUtils.mix64(seed ^ 0x574149545f524e47L)));
    }

    private static SquareLattice lattice(int side, int mask) {
        SquareLattice graph = new SquareLattice(side);
        for (int edge = 0; edge < graph.initialEdgeCount(); edge++) if ((mask & (1 << edge)) == 0) graph.removeEdge(edge);
        return graph;
    }

    private static void checkBin(long observed, int trials, double probability, String message) {
        double expected = trials * probability;
        double tolerance = 7 * Math.sqrt(trials * probability * (1 - probability)) + 4;
        require(Math.abs(observed - expected) <= tolerance, message + " observed=" + observed + " expected=" + expected);
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    /** Independent topology edge-list BFS and exhaustive path enumeration for tiny lattices. */
    private static final class Reference {
        final int n;
        final int[][] edges;
        final boolean[] active;
        Reference(SquareLattice graph) {
            n = graph.vertexCount();
            int side = graph.sideLength();
            edges = new int[graph.initialEdgeCount()][2]; active = new boolean[edges.length];
            int index = 0;
            for (int row = 0; row < side; row++) for (int col = 0; col + 1 < side; col++) {
                edges[index++] = new int[] {row * side + col, row * side + col + 1};
            }
            for (int row = 0; row + 1 < side; row++) for (int col = 0; col < side; col++) {
                edges[index++] = new int[] {row * side + col, (row + 1) * side + col};
            }
            for (int edge = 0; edge < edges.length; edge++) active[edge] = graph.isEdgeActive(edge);
        }
        int other(int edge, int vertex) {
            return edges[edge][0] == vertex ? edges[edge][1] : edges[edge][1] == vertex ? edges[edge][0] : -1;
        }
        int distance(int source, int target) { return distances(source)[target]; }
        int[] distances(int source) {
            int[] d = new int[n], queue = new int[n]; Arrays.fill(d, -1);
            int head = 0, tail = 0; d[source] = 0; queue[tail++] = source;
            while (head < tail) {
                int current = queue[head++];
                for (int edge = 0; edge < edges.length; edge++) if (active[edge]) {
                    int next = other(edge, current);
                    if (next >= 0 && d[next] < 0) { d[next] = d[current] + 1; queue[tail++] = next; }
                }
            }
            return d;
        }
        List<int[]> shortestPaths(int source, int target) {
            int[] d = distances(source); List<int[]> result = new ArrayList<>();
            enumerate(source, target, d, new int[d[target]], 0, result); return result;
        }
        void enumerate(int current, int target, int[] d, int[] path, int depth, List<int[]> result) {
            if (current == target) { result.add(path.clone()); return; }
            if (depth >= path.length) return;
            for (int edge = 0; edge < edges.length; edge++) if (active[edge]) {
                int next = other(edge, current);
                if (next >= 0 && d[next] == depth + 1) {
                    path[depth] = edge; enumerate(next, target, d, path, depth + 1, result);
                }
            }
        }
    }
}
