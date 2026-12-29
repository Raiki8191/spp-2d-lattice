package spp;

import static org.junit.jupiter.api.Assertions.*;
import java.util.HashSet;
import java.util.Random;
import java.util.Set;
import org.junit.jupiter.api.Test;

class RewiredTorusTest {
    @Test void qZeroIsExactlyTheTorus() {
        for (int L : new int[] {3,4,5,8}) {
            var generated = RewiredTorus.generate(L, 0, 42);
            var graph = generated.graph();
            assertEquals(2 * L * L, graph.initialEdgeCount());
            assertEquals(L * L, graph.vertexCount());
            assertEquals(0, generated.rewired());
            Set<String> actual = new HashSet<>(), expected = new HashSet<>();
            for (int v = 0; v < L * L; v++) {
                assertEquals(4, graph.degree(v));
                expected.add(pair(v, (v / L) * L + (v % L + 1) % L));
                expected.add(pair(v, ((v / L + 1) % L) * L + v % L));
            }
            for (int e = 0; e < graph.initialEdgeCount(); e++) actual.add(pair(graph.edgeSource(e), graph.edgeTarget(e)));
            assertEquals(expected, actual);
        }
    }

    @Test void constraintsAndReproducibilityHoldAtAllPilotQValues() {
        for (int L : new int[] {6,10}) for (double q : new double[] {0,.05,.3,1}) {
            for (int seed = 0; seed < 10; seed++) {
                var first = RewiredTorus.generate(L, q, seed);
                var second = RewiredTorus.generate(L, q, seed);
                assertArrayEquals(first.typeB(), second.typeB());
                var graph = first.graph();
                Set<String> seen = new HashSet<>();
                int countB = 0, degreeSum = 0;
                for (int v = 0; v < L * L; v++) { assertTrue(graph.degree(v) >= 2); degreeSum += graph.degree(v); }
                assertEquals(4 * L * L, degreeSum);
                int[][] original = first.originalEdges(); boolean[] types = first.typeB();
                for (int e = 0; e < graph.initialEdgeCount(); e++) {
                    int u = graph.edgeSource(e), v = graph.edgeTarget(e);
                    assertEquals(original[e][0], u); assertNotEquals(u, v);
                    assertTrue(seen.add(pair(u,v)));
                    assertEquals(second.graph().edgeSource(e), u); assertEquals(second.graph().edgeTarget(e), v);
                    if (types[e]) { countB++; assertFalse(RewiredTorus.nearest(L,u,v)); }
                    else assertEquals(original[e][1], v);
                }
                assertEquals(first.rewired(), countB);
                assertEquals(2 * L * L, first.decisions());
                if (q == 1) assertEquals(graph.initialEdgeCount(), countB);
            }
        }
    }

    @Test void eachOriginalEdgeReceivesExactlyOneDecisionAndAllowedSetIsUniformlyIndexed() {
        class Counting extends Random {
            int decisions, selections;
            Counting() { super(53); }
            @Override public double nextDouble() { decisions++; return .2; }
            @Override public int nextInt(int bound) { selections++; return super.nextInt(bound); }
        }
        Counting rng = new Counting();
        var generated = RewiredTorus.generate(6, .3, 53, rng);
        assertEquals(72, rng.decisions); assertEquals(72, rng.selections);
        assertEquals(72, generated.rewired());
    }
    private static String pair(int u, int v) { return Math.min(u,v) + ":" + Math.max(u,v); }
}
