package spp;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class SimpleGraphTest {
    @Test
    void preservesEdgeOrderAndBothUndirectedIncidencesIncludingIsolatedVertices() {
        int[][] endpoints = {{2, 0}, {1, 2}};
        SimpleGraph graph = new SimpleGraph(4, endpoints);
        endpoints[0][0] = 3;

        assertEquals(4, graph.vertexCount());
        assertEquals(2, graph.initialEdgeCount());
        assertEquals(0, graph.degree(3));
        assertEquals(2, graph.edgeSource(0));
        assertEquals(0, graph.edgeTarget(0));
        assertEquals(2, graph.degree(2));
        assertEquals(0, graph.neighbor(2, 0));
        assertEquals(0, graph.edgeId(2, 0));
        assertEquals(1, graph.neighbor(2, 1));
        assertEquals(1, graph.edgeId(2, 1));
        assertEquals(2, graph.neighbor(0, 0));
        assertEquals(0, graph.edgeId(0, 0));

        assertTrue(graph.removeEdge(0));
        assertFalse(graph.removeEdge(0));
        assertFalse(graph.isEdgeActive(0));
        assertTrue(graph.isEdgeActive(1));
        assertEquals(1, graph.removedEdgeCount());
        assertEquals(1, graph.remainingEdgeCount());
        assertEquals(2, graph.degree(2), "degree describes topology, including inactive edges");
        assertEquals(3, new ClusterAnalyzer().analyze(graph).componentCount());
    }

    @Test
    void edgelessGraphRetainsAllVertices() {
        SimpleGraph graph = new SimpleGraph(3, new int[0][2]);
        assertEquals(3, new ClusterAnalyzer().analyze(graph).componentCount());
        assertEquals(0, graph.remainingEdgeCount());
    }

    @Test
    void rejectsInvalidTopologyAndAccess() {
        assertThrows(IllegalArgumentException.class, () -> new SimpleGraph(0, new int[0][2]));
        assertThrows(IllegalArgumentException.class,
                () -> new SimpleGraph(Integer.MAX_VALUE, new int[0][2]));
        assertThrows(IllegalArgumentException.class, () -> new SimpleGraph(2, null));
        assertThrows(IllegalArgumentException.class, () -> new SimpleGraph(2, new int[][] {null}));
        assertThrows(IllegalArgumentException.class, () -> new SimpleGraph(2, new int[][] {{0}}));
        assertThrows(IllegalArgumentException.class, () -> new SimpleGraph(2, new int[][] {{0, 0}}));
        assertThrows(IllegalArgumentException.class, () -> new SimpleGraph(2, new int[][] {{0, 2}}));
        assertThrows(IllegalArgumentException.class, () -> new SimpleGraph(2, new int[][] {{-1, 1}}));
        assertThrows(IllegalArgumentException.class,
                () -> new SimpleGraph(2, new int[][] {{0, 1}, {1, 0}}));
        SimpleGraph graph = new SimpleGraph(2, new int[][] {{0, 1}});
        assertThrows(IllegalArgumentException.class, () -> graph.degree(-1));
        assertThrows(IllegalArgumentException.class, () -> graph.degree(2));
        assertThrows(IllegalArgumentException.class, () -> graph.neighbor(0, 1));
        assertThrows(IllegalArgumentException.class, () -> graph.edgeId(0, -1));
        assertThrows(IllegalArgumentException.class, () -> graph.removeEdge(1));
        assertThrows(IllegalArgumentException.class, () -> graph.edgeSource(-1));
    }
}
