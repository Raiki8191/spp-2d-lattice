package spp;

/** Immutable undirected topology with mutable active-edge state. */
public interface ActiveGraph {
    int vertexCount();

    int initialEdgeCount();

    int remainingEdgeCount();

    int removedEdgeCount();

    /** Number of topology incidences, including inactive edges. */
    int degree(int vertexId);

    int neighbor(int vertexId, int neighborIndex);

    int edgeId(int vertexId, int neighborIndex);

    boolean isEdgeActive(int edgeId);

    boolean removeEdge(int edgeId);
}
