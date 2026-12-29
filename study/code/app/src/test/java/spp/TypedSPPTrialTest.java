package spp;

import static org.junit.jupiter.api.Assertions.*;
import java.util.Arrays;
import java.util.Random;
import org.junit.jupiter.api.Test;

class TypedSPPTrialTest {
    private static final int[][] EDGES = {{0,1},{1,2},{2,3},{3,0},{0,2}};

    @Test void typesAndRequestEventsAgreeWithIndependentReplay() {
        for (int budget : new int[] {1, 2, 4}) {
            boolean[] types = {false,true,false,true,false};
            var result = TypedSPPTrial.run(new SimpleGraph(4, EDGES), types, budget, 11, 22, 10000);
            assertEquals("ALL_EDGES_REMOVED", result.stopReason());
            assertEquals(result.requests(), result.accepted() + result.rejected());
            SimpleGraph replay = new SimpleGraph(4, EDGES);
            int a = 3, b = 2, best = -1, dropMax = -1;
            for (int i = 0; i < result.removals().size(); i++) {
                var removal = result.removals().get(i);
                assertTrue(removal.edgeIds().length <= budget);
                if (budget == 1) assertEquals(1, removal.edgeIds().length);
                for (int edge : removal.edgeIds()) {
                    assertTrue(replay.removeEdge(edge));
                    if (types[edge]) b--; else a--;
                }
                var state = result.states().get(i + 1);
                assertEquals(a, state.remainingA()); assertEquals(b, state.remainingB());
                // Independent tiny-graph transitive closure; no production component analyzer.
                boolean[][] reach = new boolean[4][4];
                for (int v = 0; v < 4; v++) reach[v][v] = true;
                for (int e = 0; e < EDGES.length; e++) if (replay.isEdgeActive(e))
                    reach[EDGES[e][0]][EDGES[e][1]] = reach[EDGES[e][1]][EDGES[e][0]] = true;
                for (int k = 0; k < 4; k++) for (int v = 0; v < 4; v++) for (int w = 0; w < 4; w++)
                    reach[v][w] |= reach[v][k] && reach[k][w];
                int largest = 0;
                for (boolean[] row : reach) { int count = 0; for (boolean x : row) if (x) count++; largest = Math.max(largest, count); }
                assertEquals(largest, state.largest());
                int drop = result.states().get(i).largest() - largest;
                if (drop > dropMax) { dropMax = drop; best = i + 1; }
            }
            assertEquals(best, result.maxEvent());
            assertEquals(5, result.states().getLast().removed());
        }
    }

    @Test void c1EveryActiveEdgeHasExactlyTwoAcceptingOrderedPairs() {
        for (int mask = 0; mask < 32; mask++) {
            int[] counts = new int[EDGES.length];
            for (int s = 0; s < 4; s++) for (int t = 0; t < 4; t++) if (s != t) {
                SimpleGraph graph = new SimpleGraph(4, EDGES);
                for (int e = 0; e < EDGES.length; e++) if ((mask & (1 << e)) != 0) graph.removeEdge(e);
                new SPPSimulator(graph, 1, new Random(1), new Random(2),
                        (step, source, target, path) -> { assertEquals(1, path.distance()); counts[path.edgeIds()[0]]++; })
                        .processRequest(s, t);
            }
            for (int e = 0; e < EDGES.length; e++) assertEquals((mask & (1 << e)) == 0 ? 2 : 0, counts[e]);
        }
    }

    @Test void labelsDoNotAffectPathsAndSeedsReproduceHistory() {
        var a = TypedSPPTrial.run(new SimpleGraph(4, EDGES), new boolean[5], 4, 12, 34, 10000);
        boolean[] allB = new boolean[5]; Arrays.fill(allB, true);
        var b = TypedSPPTrial.run(new SimpleGraph(4, EDGES), allB, 4, 12, 34, 10000);
        assertEquals(a.requests(), b.requests());
        assertEquals(a.removals().size(), b.removals().size());
        for (int i = 0; i < a.removals().size(); i++) {
            assertEquals(a.removals().get(i).demandIndex(), b.removals().get(i).demandIndex());
            assertArrayEquals(a.removals().get(i).edgeIds(), b.removals().get(i).edgeIds());
        }
        assertTrue(Double.isNaN(a.states().getFirst().survivalB(a.initialB())));
        assertTrue(Double.isNaN(b.states().getFirst().survivalA(b.initialA())));
        assertTrue(Double.isNaN(a.states().getFirst().S()));
    }

    @Test void disconnectedInitialGraphIsKeptAndRequestCapIsExplicit() {
        var result = TypedSPPTrial.run(new SimpleGraph(5, new int[][] {{0,1},{2,3}}),
                new boolean[] {false,true}, 5, 5, 6, 1);
        assertEquals(5, result.N()); assertEquals(3, result.states().getFirst().componentCount());
        assertEquals(2, result.states().getFirst().largest());
        assertEquals("MAX_REQUESTS", result.stopReason());
    }
}
