package spp;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ErGraphGeneratorTest {
    @Test
    void generatesRoundedFixedEdgeCountWithoutLoopsOrDuplicatesInSortedOrder() {
        SimpleGraph graph = ErGraphGenerator.generate(25, 3.3, 42L);
        assertEquals(25, graph.vertexCount());
        assertEquals(41, graph.initialEdgeCount());
        Set<Long> edges = new HashSet<>();
        long previous = -1;
        for (int edge = 0; edge < graph.initialEdgeCount(); edge++) {
            int source = graph.edgeSource(edge);
            int target = graph.edgeTarget(edge);
            long key = (long) source * graph.vertexCount() + target;
            assertTrue(source < target);
            assertTrue(key > previous);
            assertTrue(edges.add(key));
            previous = key;
        }
    }

    @Test
    void fixedSeedReproducesTopologyAndDifferentSeedsCanDiffer() {
        SimpleGraph first = ErGraphGenerator.generate(20, 4.0, 123L);
        SimpleGraph second = ErGraphGenerator.generate(20, 4.0, 123L);
        SimpleGraph other = ErGraphGenerator.generate(20, 4.0, 456L);
        boolean difference = false;
        for (int edge = 0; edge < first.initialEdgeCount(); edge++) {
            assertEquals(first.edgeSource(edge), second.edgeSource(edge));
            assertEquals(first.edgeTarget(edge), second.edgeTarget(edge));
            difference |= first.edgeSource(edge) != other.edgeSource(edge)
                    || first.edgeTarget(edge) != other.edgeTarget(edge);
        }
        assertTrue(difference);
    }

    @Test
    void completeGraphContainsEveryPossibleEdgeAndNoRejectionBiasIsNeeded() {
        SimpleGraph graph = ErGraphGenerator.generate(8, 7.0, 1L);
        assertEquals(28, graph.initialEdgeCount());
        for (int vertex = 0; vertex < 8; vertex++) {
            assertEquals(7, graph.degree(vertex));
        }
        int edge = 0;
        for (int source = 0; source < 8; source++) {
            for (int target = source + 1; target < 8; target++) {
                assertEquals(source, graph.edgeSource(edge));
                assertEquals(target, graph.edgeTarget(edge++));
            }
        }
    }

    @Test
    void allowsDisconnectedGraphsAndZeroEdgesWithoutConnectivityConditioning() {
        SimpleGraph graph = ErGraphGenerator.generate(5, 0.0, 9L);
        assertEquals(0, graph.initialEdgeCount());
        assertEquals(5, new ClusterAnalyzer().analyze(graph).componentCount());
        assertEquals(1, ErGraphGenerator.generate(1, 0.0, 9L).vertexCount());
        assertEquals(1, ErGraphGenerator.generate(3, 0.5, 9L).initialEdgeCount());
    }

    @Test
    void completeGraphIndicesUseLongForSparseLargeVertexSets() {
        SimpleGraph graph = ErGraphGenerator.generate(100_000, 0.0002, 123L);
        assertEquals(10, graph.initialEdgeCount());
        for (int edge = 0; edge < graph.initialEdgeCount(); edge++) {
            assertTrue(graph.edgeSource(edge) >= 0);
            assertTrue(graph.edgeSource(edge) < graph.edgeTarget(edge));
            assertTrue(graph.edgeTarget(edge) < graph.vertexCount());
        }
    }

    @Test
    void rejectsNonfiniteImpossibleAndUnstorableParameters() {
        assertThrows(IllegalArgumentException.class, () -> ErGraphGenerator.generate(0, 0.0, 1L));
        assertThrows(IllegalArgumentException.class,
                () -> ErGraphGenerator.generate(Integer.MAX_VALUE, 0.0, 1L));
        for (double degree : new double[] {-0.1, Double.NaN, Double.POSITIVE_INFINITY, 4.1}) {
            assertThrows(IllegalArgumentException.class, () -> ErGraphGenerator.generate(5, degree, 1L));
        }
        assertThrows(IllegalArgumentException.class,
                () -> ErGraphGenerator.generate(100_000, 99_999.0, 1L));
    }
}
