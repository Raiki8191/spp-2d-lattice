package spp;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;
import spp.FragmentationAnalysis.Analysis;
import spp.FragmentationAnalysis.Removal;
import spp.FragmentationAnalysis.Snapshot;
import spp.FragmentationAnalysis.State;

class FragmentationAnalysisTest {
    @Test
    void everySmallCycleDeletionOrderMatchesIndependentForwardBfsAtEveryState() {
        int[][] topology = {{0, 1}, {1, 3}, {3, 2}, {2, 0}};
        List<int[]> permutations = new ArrayList<>();
        permutations(new int[] {0, 1, 2, 3}, 0, permutations);
        for (int[] order : permutations) {
            List<Removal> removals = new ArrayList<>();
            for (int k = 0; k < order.length; k++) {
                int edgeId = order[k];
                removals.add(new Removal(2L * k + 1, topology[edgeId][0],
                        topology[edgeId][1], new int[] {edgeId}));
            }
            assertEveryState(4, topology, removals);
        }
    }

    @Test
    void disconnectedInitialGraphIsolatesAndRepeatedComponentSizesAreIncluded() {
        int[][] topology = {{0, 1}, {1, 2}, {3, 4}, {4, 5}};
        List<Removal> removals = List.of(new Removal(1, 1, 2, new int[] {1}),
                new Removal(7, 3, 5, new int[] {2, 3}));
        Analysis analysis = assertEveryState(8, topology, removals);
        assertArrayEquals(new int[] {3, 3, 1, 1, 0}, analysis.state(0).sizes());
        assertEquals(11.0 / 5, analysis.state(0).meanClusterSize());
        assertEquals(3.0 / 8, analysis.state(0).P(8));
        assertTrue(analysis.state(0).meanClusterSizeDefined());
    }

    @Test
    void wholeDemandAndSingleEdgeMaximaHaveDistinctBeforeAfterStates() {
        int[][] topology = chain(6);
        Removal removal = new Removal(9, 1, 3, new int[] {1, 2});
        Analysis analysis = assertEveryState(6, topology, List.of(removal));
        assertEquals("DEMAND", analysis.demandEvent().eventType());
        assertEquals(0, analysis.demandEvent().beforeEdgeIndex());
        assertEquals(2, analysis.demandEvent().afterEdgeIndex());
        assertEquals(9, analysis.demandEvent().demandIndex());
        assertEquals(3, analysis.state(0).largestClusterSize()
                - analysis.state(2).largestClusterSize());
        assertEquals("EDGE", analysis.edgeEvent().eventType());
        assertEquals(0, analysis.edgeEvent().beforeEdgeIndex());
        assertEquals(1, analysis.edgeEvent().afterEdgeIndex());
        assertEquals(2, analysis.state(0).largestClusterSize()
                - analysis.state(1).largestClusterSize());
        assertArrayEquals(new int[] {1, 2}, analysis.edgeEvent().pathEdgeIds());
        assertEquals(2, analysis.edgeEvent().pathLength());
    }

    @Test
    void aBridgeSplitsLargestComponentIntoTwoEqualHalvesAndSnapshotsAreCanonical() {
        SimpleGraph graph = finalGraph(6, chain(6), List.of(new Removal(1, 2, 3, new int[] {2})));
        boolean[] before = activeEdges(graph);
        Analysis analysis = FragmentationAnalysis.analyze(graph,
                List.of(new Removal(1, 2, 3, new int[] {2})));
        assertArrayEquals(new int[] {3, 3, 0, 0, 0}, analysis.state(1).sizes());
        assertEquals(3.0, analysis.state(1).meanClusterSize());
        Snapshot split = FragmentationAnalysis.snapshot(graph, analysis, 1);
        assertArrayEquals(new int[] {0, 0, 0, 3, 3, 3}, split.componentIds());
        assertArrayEquals(new int[] {3, 3, 3, 3, 3, 3}, split.componentSizes());
        Snapshot initial = FragmentationAnalysis.snapshot(graph, analysis, 0);
        assertArrayEquals(new int[] {0, 0, 0, 0, 0, 0}, initial.componentIds());
        assertArrayEquals(new int[] {6, 6, 6, 6, 6, 6}, initial.componentSizes());
        assertArrayEquals(before, activeEdges(graph));
    }

    @Test
    void tiesSelectEarliestAcceptedDemandAndEarliestDeletedEdge() {
        List<Removal> removals = List.of(new Removal(2, 0, 1, new int[] {0}),
                new Removal(20, 1, 2, new int[] {1}),
                new Removal(25, 2, 3, new int[] {2}));
        Analysis analysis = assertEveryState(4, chain(4), removals);
        assertEquals(2, analysis.demandEvent().demandIndex());
        assertEquals(2, analysis.edgeEvent().demandIndex());
        assertEquals(1, analysis.edgeEvent().afterEdgeIndex());
    }

    @Test
    void c1EventsCoincideForEveryPermutation() {
        int[][] topology = {{0, 1}, {1, 3}, {3, 2}, {2, 0}};
        List<int[]> orders = new ArrayList<>();
        permutations(new int[] {0, 1, 2, 3}, 0, orders);
        for (int[] order : orders) {
            List<Removal> history = new ArrayList<>();
            for (int k = 0; k < order.length; k++) {
                int edgeId = order[k];
                history.add(new Removal(k + 1, topology[edgeId][0], topology[edgeId][1],
                        new int[] {edgeId}));
            }
            Analysis analysis = FragmentationAnalysis.analyze(finalGraph(4, topology, history), history);
            assertEquals(analysis.demandEvent().beforeEdgeIndex(), analysis.edgeEvent().beforeEdgeIndex());
            assertEquals(analysis.demandEvent().afterEdgeIndex(), analysis.edgeEvent().afterEdgeIndex());
            assertEquals(analysis.demandEvent().demandIndex(), analysis.edgeEvent().demandIndex());
        }
    }

    @Test
    void noDeletionHasNoEventsAndSIsExplicitlyUndefinedForConnectedGraph() {
        Analysis connected = assertEveryState(4, chain(4), List.of());
        assertNull(connected.demandEvent());
        assertNull(connected.edgeEvent());
        assertTrue(Double.isNaN(connected.state(0).meanClusterSize()));
        assertFalse(connected.state(0).meanClusterSizeDefined());
        assertArrayEquals(new int[] {4, 0, 0, 0, 0}, connected.state(0).sizes());
        Analysis singleton = assertEveryState(1, new int[0][2], List.of());
        assertTrue(Double.isNaN(singleton.state(0).meanClusterSize()));
        Analysis isolates = assertEveryState(3, new int[0][2], List.of());
        assertEquals(1.0, isolates.state(0).meanClusterSize());
    }

    @Test
    void zeroDropEventsUseFirstAcceptedDemandAndItsFirstEdge() {
        int[][] topology = {{0, 1}, {1, 3}, {3, 2}, {2, 0}};
        List<Removal> history = List.of(new Removal(4, 0, 1, new int[] {0}));
        Analysis analysis = assertEveryState(4, topology, history);
        assertEquals(4, analysis.demandEvent().demandIndex());
        assertEquals(4, analysis.edgeEvent().demandIndex());
        assertEquals(4, analysis.state(1).largestClusterSize());
    }

    @Test
    void largeSquaredSizeSumDoesNotOverflowAnInt() {
        int n = 100_000;
        List<Removal> history = List.of(new Removal(1, n / 2 - 1, n / 2,
                new int[] {n / 2 - 1}));
        Analysis analysis = FragmentationAnalysis.analyze(finalGraph(n, chain(n), history), history);
        assertArrayEquals(new int[] {50_000, 50_000, 0, 0, 0}, analysis.state(1).sizes());
        assertEquals(50_000.0, analysis.state(1).meanClusterSize());
    }

    @Test
    void historiesMustBeCompleteUniqueOrderedAndContinuous() {
        SimpleGraph graph = new SimpleGraph(4, chain(4));
        graph.removeEdge(0);
        assertThrows(IllegalArgumentException.class, () -> FragmentationAnalysis.analyze(graph, List.of()));
        assertThrows(IllegalArgumentException.class, () -> FragmentationAnalysis.analyze(graph,
                List.of(new Removal(1, 1, 2, new int[] {1}))));
        assertThrows(IllegalArgumentException.class, () -> FragmentationAnalysis.analyze(graph,
                List.of(new Removal(1, 0, 1, new int[] {0}), new Removal(2, 0, 1, new int[] {0}))));

        SimpleGraph twoRemoved = new SimpleGraph(4, chain(4));
        twoRemoved.removeEdge(0);
        twoRemoved.removeEdge(2);
        assertThrows(IllegalArgumentException.class, () -> FragmentationAnalysis.analyze(twoRemoved,
                List.of(new Removal(1, 0, 3, new int[] {0, 2}))));
        assertThrows(IllegalArgumentException.class, () -> FragmentationAnalysis.analyze(twoRemoved,
                List.of(new Removal(2, 0, 1, new int[] {0}), new Removal(2, 2, 3, new int[] {2}))));
        assertThrows(IllegalArgumentException.class, () -> FragmentationAnalysis.analyze(twoRemoved,
                List.of(new Removal(2, 4, 1, new int[] {0}), new Removal(3, 2, 3, new int[] {2}))));
        assertThrows(IllegalArgumentException.class, () -> FragmentationAnalysis.analyze(graph,
                List.of(new Removal(1, 0, 2, new int[] {0}))));
    }

    @Test
    void returnedArraysAndListsCannotModifyAnalysis() {
        int[] input = {0};
        Removal removal = new Removal(1, 0, 1, input);
        input[0] = 99;
        Analysis analysis = FragmentationAnalysis.analyze(finalGraph(2, chain(2), List.of(removal)),
                List.of(removal));
        removal.edgeIds()[0] = 99;
        analysis.state(0).sizes()[0] = 99;
        analysis.edgeEvent().pathEdgeIds()[0] = 99;
        assertArrayEquals(new int[] {0}, removal.edgeIds());
        assertArrayEquals(new int[] {2, 0, 0, 0, 0}, analysis.state(0).sizes());
        assertArrayEquals(new int[] {0}, analysis.edgeEvent().pathEdgeIds());
        assertThrows(UnsupportedOperationException.class, () -> analysis.states().clear());
        assertThrows(UnsupportedOperationException.class, () -> analysis.removals().clear());
        Snapshot snapshot = FragmentationAnalysis.snapshot(finalGraph(2, chain(2), List.of(removal)),
                analysis, 1);
        snapshot.componentIds()[0] = 99;
        snapshot.componentSizes()[0] = 99;
        assertArrayEquals(new int[] {0, 1}, snapshot.componentIds());
        assertArrayEquals(new int[] {1, 1}, snapshot.componentSizes());
    }

    private static Analysis assertEveryState(int n, int[][] topology, List<Removal> history) {
        SimpleGraph graph = finalGraph(n, topology, history);
        boolean[] unchanged = activeEdges(graph);
        Analysis analysis = FragmentationAnalysis.analyze(graph, history);
        List<Integer> order = new ArrayList<>();
        for (Removal removal : history) {
            for (int edgeId : removal.edgeIds()) { order.add(edgeId); }
        }
        assertEquals(order.size() + 1, analysis.states().size());
        for (int k = 0; k <= order.size(); k++) {
            Oracle expected = forwardBfs(n, topology, order.subList(0, k));
            State actual = analysis.state(k);
            assertEquals(k, actual.edgeIndex());
            assertArrayEquals(expected.top, actual.sizes());
            assertEquals(expected.count, actual.componentCount());
            if (Double.isNaN(expected.mean)) { assertTrue(Double.isNaN(actual.meanClusterSize())); }
            else { assertEquals(expected.mean, actual.meanClusterSize(), 1e-12); }
            Snapshot snapshot = FragmentationAnalysis.snapshot(graph, analysis, k);
            assertArrayEquals(expected.ids, snapshot.componentIds());
            assertArrayEquals(expected.sizes, snapshot.componentSizes());
        }
        assertArrayEquals(unchanged, activeEdges(graph));
        return analysis;
    }

    /** Independent forward component search; no Union-Find or production endpoint helper. */
    private static Oracle forwardBfs(int n, int[][] topology, List<Integer> deleted) {
        boolean[] inactive = new boolean[topology.length];
        for (int edge : deleted) { inactive[edge] = true; }
        int[] ids = new int[n];
        Arrays.fill(ids, -1);
        int[] sizes = new int[n];
        List<Integer> components = new ArrayList<>();
        for (int start = 0; start < n; start++) {
            if (ids[start] != -1) { continue; }
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            List<Integer> members = new ArrayList<>();
            queue.add(start);
            ids[start] = start;
            while (!queue.isEmpty()) {
                int vertex = queue.remove();
                members.add(vertex);
                for (int edge = 0; edge < topology.length; edge++) {
                    if (inactive[edge]) { continue; }
                    int neighbor = topology[edge][0] == vertex ? topology[edge][1]
                            : topology[edge][1] == vertex ? topology[edge][0] : -1;
                    if (neighbor >= 0 && ids[neighbor] == -1) {
                        ids[neighbor] = start;
                        queue.add(neighbor);
                    }
                }
            }
            for (int vertex : members) { sizes[vertex] = members.size(); }
            components.add(members.size());
        }
        components.sort((a, b) -> Integer.compare(b, a));
        int[] top = new int[5];
        for (int rank = 0; rank < Math.min(5, components.size()); rank++) {
            top[rank] = components.get(rank);
        }
        long numerator = 0;
        long denominator = 0;
        for (int rank = 1; rank < components.size(); rank++) {
            long size = components.get(rank);
            numerator += size * size;
            denominator += size;
        }
        return new Oracle(top, components.size(), denominator == 0 ? Double.NaN
                : (double) numerator / denominator, ids, sizes);
    }

    private record Oracle(int[] top, int count, double mean, int[] ids, int[] sizes) {}

    private static SimpleGraph finalGraph(int n, int[][] topology, List<Removal> history) {
        SimpleGraph graph = new SimpleGraph(n, topology);
        for (Removal removal : history) {
            for (int edge : removal.edgeIds()) { graph.removeEdge(edge); }
        }
        return graph;
    }

    private static int[][] chain(int n) {
        int[][] edges = new int[n - 1][2];
        for (int i = 0; i < n - 1; i++) { edges[i] = new int[] {i, i + 1}; }
        return edges;
    }

    private static boolean[] activeEdges(ActiveGraph graph) {
        boolean[] active = new boolean[graph.initialEdgeCount()];
        for (int edge = 0; edge < active.length; edge++) { active[edge] = graph.isEdgeActive(edge); }
        return active;
    }

    private static void permutations(int[] values, int index, List<int[]> output) {
        if (index == values.length) { output.add(values.clone()); return; }
        for (int i = index; i < values.length; i++) {
            int temporary = values[index]; values[index] = values[i]; values[i] = temporary;
            permutations(values, index + 1, output);
            temporary = values[index]; values[index] = values[i]; values[i] = temporary;
        }
    }
}
