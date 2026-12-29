package spp;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/** Small-run, request-level recorder. Edge types never enter the SPP selection rule. */
public final class TypedSPPTrial {
    private TypedSPPTrial() {}

    public record State(long step, int removed, int remainingA, int remainingB,
                        int componentCount, int largest, double S) {
        public double r(int initialEdges) { return (double) removed / initialEdges; }
        public double survivalA(int initialA) {
            return initialA == 0 ? Double.NaN : (double) remainingA / initialA;
        }
        public double survivalB(int initialB) {
            return initialB == 0 ? Double.NaN : (double) remainingB / initialB;
        }
    }

    /** maxEvent indexes the after-state; -1 means no accepted request. */
    public record Result(int N, int initialA, int initialB, long pairSeed, long pathSeed,
                         long requests, long accepted, long rejected, String stopReason,
                         long elapsedNanos, List<State> states,
                         List<FragmentationAnalysis.Removal> removals, int maxEvent) {
        public Result {
            states = List.copyOf(states);
            removals = List.copyOf(removals);
        }
    }

    /** Mutates graph; requires every initial edge active. true denotes type B. */
    public static Result run(SimpleGraph graph, boolean[] typeB, int budget,
                             long pairSeed, long pathSeed, long maxRequests) {
        if (graph == null || typeB == null || typeB.length != graph.initialEdgeCount()
                || graph.removedEdgeCount() != 0 || graph.initialEdgeCount() == 0
                || maxRequests < 1) throw new IllegalArgumentException("invalid fresh trial");
        boolean[] labels = typeB.clone();
        int initialB = 0;
        for (boolean b : labels) if (b) initialB++;
        int initialA = labels.length - initialB;
        int[] remaining = {initialA, initialB};
        boolean[] removed = new boolean[labels.length];
        List<FragmentationAnalysis.Removal> history = new ArrayList<>();
        List<State> states = new ArrayList<>();
        ClusterAnalyzer analyzer = new ClusterAnalyzer();
        states.add(measure(graph, analyzer, 0, remaining));
        long started = System.nanoTime();
        SPPSimulator simulator = new SPPSimulator(graph, budget, new Random(pairSeed),
                new Random(pathSeed), (step, source, target, path) -> {
                    for (int edge : path.edgeIds()) {
                        if (removed[edge]) throw new IllegalStateException("duplicate deletion");
                        removed[edge] = true;
                        remaining[labels[edge] ? 1 : 0]--;
                    }
                    if (remaining[0] + remaining[1] != graph.remainingEdgeCount())
                        throw new IllegalStateException("type counts disagree with graph");
                    history.add(new FragmentationAnalysis.Removal(step, source, target, path.edgeIds()));
                    states.add(measure(graph, analyzer, step, remaining));
                });
        while (graph.remainingEdgeCount() > 0 && simulator.getStep() < maxRequests) simulator.step();
        int best = -1, largestDrop = -1;
        for (int i = 1; i < states.size(); i++) {
            int drop = states.get(i - 1).largest() - states.get(i).largest();
            if (drop > largestDrop) { largestDrop = drop; best = i; }
        }
        return new Result(graph.vertexCount(), initialA, initialB, pairSeed, pathSeed,
                simulator.getStep(), simulator.getAcceptedRequests(), simulator.getRejectedRequests(),
                graph.remainingEdgeCount() == 0 ? "ALL_EDGES_REMOVED" : "MAX_REQUESTS",
                System.nanoTime() - started, states, history, best);
    }

    private static State measure(SimpleGraph graph, ClusterAnalyzer analyzer, long step, int[] counts) {
        ClusterStats stats = analyzer.analyze(graph);
        // The finite-cluster ratio is undefined for a single connected component.
        // ClusterStats uses a historical zero sentinel; expose undefined explicitly here.
        double S = stats.componentCount() == 1 ? Double.NaN : stats.meanClusterSize();
        return new State(step, graph.removedEdgeCount(), counts[0], counts[1],
                stats.componentCount(), stats.largestClusterSize(), S);
    }
}
