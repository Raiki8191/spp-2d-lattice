package spp;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class GenericShortestPathTest {
    @Test
    void asymmetricPredecessorCountsGiveEqualProbabilitiesToCompletePaths() {
        // Three shortest paths; the final predecessors carry two paths and one path respectively.
        SimpleGraph graph = new SimpleGraph(7,
                new int[][] {{0, 1}, {1, 3}, {0, 2}, {2, 3}, {3, 5}, {0, 4}, {4, 6}, {6, 5}});
        ShortestPathFinder finder = new ShortestPathFinder(graph);
        Random random = new Random(7_654_321L);
        int[] counts = new int[3];
        int samples = 12_000;
        for (int sample = 0; sample < samples; sample++) {
            ShortestPathResult path = finder.find(0, 5, 3, random).orElseThrow();
            assertEquals(3, path.distance());
            int firstEdge = path.edgeIds()[0];
            int family = firstEdge == 0 ? 0 : firstEdge == 2 ? 1 : 2;
            counts[family]++;
        }
        for (int count : counts) {
            assertTrue(count > samples * 0.30 && count < samples * 0.37,
                    "each complete path must have probability 1/3, count=" + count);
        }
    }

    @Test
    void layeredGraphWithMoreThanLongMaxShortestPathsRemainsSampleable() {
        int layers = 70;
        int target = 2 * layers + 1;
        List<int[]> endpoints = new ArrayList<>();
        endpoints.add(new int[] {0, 1});
        endpoints.add(new int[] {0, 2});
        for (int layer = 1; layer < layers; layer++) {
            int previousFirst = 2 * layer - 1;
            int nextFirst = 2 * layer + 1;
            for (int previous = previousFirst; previous < previousFirst + 2; previous++) {
                for (int next = nextFirst; next < nextFirst + 2; next++) {
                    endpoints.add(new int[] {previous, next});
                }
            }
        }
        endpoints.add(new int[] {2 * layers - 1, target});
        endpoints.add(new int[] {2 * layers, target});
        SimpleGraph graph = new SimpleGraph(target + 1, endpoints.toArray(int[][]::new));
        ShortestPathFinder finder = new ShortestPathFinder(graph);
        Random random = new Random(42L);
        // Each of the 70 layers independently offers two vertices: 2^70 complete shortest paths.
        for (int sample = 0; sample < 20; sample++) {
            ShortestPathResult path = finder.find(0, target, layers + 1, random).orElseThrow();
            assertEquals(layers + 1, path.distance());
            int current = 0;
            for (int edge : path.edgeIds()) {
                assertTrue(graph.edgeSource(edge) == current || graph.edgeTarget(edge) == current);
                current = graph.edgeSource(edge) == current
                        ? graph.edgeTarget(edge) : graph.edgeSource(edge);
            }
            assertEquals(target, current);
        }
    }

    @Test
    void genericSimulatorRejectsDisconnectedPairsAndRemovesWholeAcceptedPath() {
        SimpleGraph graph = new SimpleGraph(5, new int[][] {{0, 1}, {1, 2}, {3, 4}});
        List<int[]> observed = new ArrayList<>();
        SPPSimulator simulator = new SPPSimulator(graph, graph.vertexCount(),
                new Random(1L), new Random(2L),
                (step, source, target, path) -> {
                    assertEquals(2, graph.removedEdgeCount(), "observer sees the whole event");
                    observed.add(path.edgeIds());
                });
        assertTrue(!simulator.processRequest(0, 4).accepted());
        assertEquals(0, graph.removedEdgeCount());
        SPPStepResult accepted = simulator.processRequest(0, 2);
        assertTrue(accepted.accepted());
        assertEquals(2, accepted.removedEdgeCount());
        assertEquals(1, observed.size());
        assertEquals(1, simulator.getAcceptedRequests());
        assertEquals(1, simulator.getRejectedRequests());
    }
}
