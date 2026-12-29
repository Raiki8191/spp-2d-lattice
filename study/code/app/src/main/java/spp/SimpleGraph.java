package spp;

import java.util.Arrays;

/** An undirected simple graph whose edge IDs follow the supplied endpoint-array order. */
public final class SimpleGraph implements ActiveGraph {
    private final int vertexCount;
    private final int[] edgeSources;
    private final int[] edgeTargets;
    private final int[] offsets;
    private final int[] neighbors;
    private final int[] adjacentEdgeIds;
    private final boolean[] activeEdges;
    private int removedEdges;

    public SimpleGraph(int vertexCount, int[][] endpoints) {
        if (vertexCount < 1 || vertexCount == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("vertexCount must be positive and allow offset storage");
        }
        if (endpoints == null) {
            throw new IllegalArgumentException("endpoints must not be null");
        }
        if (2L * endpoints.length > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("adjacency storage exceeds int range");
        }
        this.vertexCount = vertexCount;
        edgeSources = new int[endpoints.length];
        edgeTargets = new int[endpoints.length];
        long[] normalizedEdges = new long[endpoints.length];
        for (int edge = 0; edge < endpoints.length; edge++) {
            int[] pair = endpoints[edge];
            if (pair == null || pair.length != 2) {
                throw new IllegalArgumentException("each edge must have exactly two endpoints");
            }
            int source = pair[0];
            int target = pair[1];
            requireVertexId(source);
            requireVertexId(target);
            if (source == target) {
                throw new IllegalArgumentException("self-loops are not allowed");
            }
            edgeSources[edge] = source;
            edgeTargets[edge] = target;
            normalizedEdges[edge] = ((long) Math.min(source, target) << 32)
                    | Integer.toUnsignedLong(Math.max(source, target));
        }
        Arrays.sort(normalizedEdges);
        for (int edge = 1; edge < normalizedEdges.length; edge++) {
            if (normalizedEdges[edge] == normalizedEdges[edge - 1]) {
                throw new IllegalArgumentException("duplicate undirected edges are not allowed");
            }
        }

        offsets = new int[vertexCount + 1];
        for (int edge = 0; edge < endpoints.length; edge++) {
            offsets[edgeSources[edge] + 1]++;
            offsets[edgeTargets[edge] + 1]++;
        }
        for (int vertex = 1; vertex <= vertexCount; vertex++) {
            offsets[vertex] += offsets[vertex - 1];
        }
        neighbors = new int[2 * endpoints.length];
        adjacentEdgeIds = new int[neighbors.length];
        int[] nextSlot = offsets.clone();
        for (int edge = 0; edge < endpoints.length; edge++) {
            int source = edgeSources[edge];
            int target = edgeTargets[edge];
            int sourceSlot = nextSlot[source]++;
            neighbors[sourceSlot] = target;
            adjacentEdgeIds[sourceSlot] = edge;
            int targetSlot = nextSlot[target]++;
            neighbors[targetSlot] = source;
            adjacentEdgeIds[targetSlot] = edge;
        }
        activeEdges = new boolean[endpoints.length];
        Arrays.fill(activeEdges, true);
    }

    @Override
    public int vertexCount() {
        return vertexCount;
    }

    @Override
    public int initialEdgeCount() {
        return activeEdges.length;
    }

    @Override
    public int remainingEdgeCount() {
        return initialEdgeCount() - removedEdges;
    }

    @Override
    public int removedEdgeCount() {
        return removedEdges;
    }

    @Override
    public int degree(int vertexId) {
        requireVertexId(vertexId);
        return offsets[vertexId + 1] - offsets[vertexId];
    }

    @Override
    public int neighbor(int vertexId, int neighborIndex) {
        return neighbors[slot(vertexId, neighborIndex)];
    }

    @Override
    public int edgeId(int vertexId, int neighborIndex) {
        return adjacentEdgeIds[slot(vertexId, neighborIndex)];
    }

    @Override
    public boolean isEdgeActive(int edgeId) {
        requireEdgeId(edgeId);
        return activeEdges[edgeId];
    }

    @Override
    public boolean removeEdge(int edgeId) {
        requireEdgeId(edgeId);
        if (!activeEdges[edgeId]) {
            return false;
        }
        activeEdges[edgeId] = false;
        removedEdges++;
        return true;
    }

    public int edgeSource(int edgeId) {
        requireEdgeId(edgeId);
        return edgeSources[edgeId];
    }

    public int edgeTarget(int edgeId) {
        requireEdgeId(edgeId);
        return edgeTargets[edgeId];
    }

    private int slot(int vertexId, int neighborIndex) {
        requireVertexId(vertexId);
        if (neighborIndex < 0 || neighborIndex >= degree(vertexId)) {
            throw new IllegalArgumentException("neighborIndex out of range: " + neighborIndex);
        }
        return offsets[vertexId] + neighborIndex;
    }

    private void requireVertexId(int vertexId) {
        if (vertexId < 0 || vertexId >= vertexCount) {
            throw new IllegalArgumentException("vertexId out of range: " + vertexId);
        }
    }

    private void requireEdgeId(int edgeId) {
        if (edgeId < 0 || edgeId >= initialEdgeCount()) {
            throw new IllegalArgumentException("edgeId out of range: " + edgeId);
        }
    }
}
