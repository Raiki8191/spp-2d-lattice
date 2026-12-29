package spp;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

/** Offline component reconstruction from the complete accepted-request deletion history.
 *
 * <p>Edge states replay path edges from source to target. These intermediate states are a secondary
 * convention; demand events compare states before and after the entire path. No method mutates the
 * graph or consumes simulation random numbers.
 */
public final class FragmentationAnalysis {
    private FragmentationAnalysis() {}

    /** One accepted request. Demand indices include intervening rejected requests. */
    public record Removal(long demandIndex, int source, int target, int[] edgeIds) {
        public Removal {
            Objects.requireNonNull(edgeIds, "edgeIds must not be null");
            if (demandIndex < 1 || source < 0 || target < 0 || source == target
                    || edgeIds.length == 0) {
                throw new IllegalArgumentException("an accepted removal needs a positive demand, "
                        + "distinct vertices and a nonempty path");
            }
            edgeIds = edgeIds.clone();
        }

        @Override public int[] edgeIds() { return edgeIds.clone(); }
    }

    /** State after edgeIndex deleted edges; missing component ranks have size zero. */
    public record State(int edgeIndex, int[] sizes, int componentCount, double meanClusterSize) {
        public State {
            Objects.requireNonNull(sizes, "sizes must not be null");
            if (edgeIndex < 0 || sizes.length != 5 || componentCount < 1 || sizes[0] < 1) {
                throw new IllegalArgumentException("invalid reconstructed state");
            }
            for (int i = 1; i < sizes.length; i++) {
                if (sizes[i] < 0 || sizes[i] > sizes[i - 1]) {
                    throw new IllegalArgumentException("component sizes must be descending");
                }
            }
            if ((!Double.isNaN(meanClusterSize)
                    && (!Double.isFinite(meanClusterSize) || meanClusterSize <= 0.0))
                    || (Double.isNaN(meanClusterSize) != (componentCount == 1))) {
                throw new IllegalArgumentException("S is undefined exactly for a single component");
            }
            sizes = sizes.clone();
        }

        @Override public int[] sizes() { return sizes.clone(); }
        public int largestClusterSize() { return sizes[0]; }
        public double P(int vertexCount) {
            if (vertexCount < sizes[0]) {
                throw new IllegalArgumentException("vertex count is smaller than largest component");
            }
            return (double) sizes[0] / vertexCount;
        }
        public boolean meanClusterSizeDefined() { return !Double.isNaN(meanClusterSize); }
    }

    /** A selected maximum-drop event, retaining the complete parent request path. */
    public record Event(
            String eventType, int beforeEdgeIndex, int afterEdgeIndex, long demandIndex,
            int source, int target, int pathLength, int[] pathEdgeIds) {
        public Event {
            Objects.requireNonNull(pathEdgeIds, "pathEdgeIds must not be null");
            if ((!"DEMAND".equals(eventType) && !"EDGE".equals(eventType))
                    || beforeEdgeIndex < 0 || afterEdgeIndex <= beforeEdgeIndex
                    || demandIndex < 1 || pathLength < 1 || pathLength != pathEdgeIds.length) {
                throw new IllegalArgumentException("invalid fragmentation event");
            }
            pathEdgeIds = pathEdgeIds.clone();
        }

        @Override public int[] pathEdgeIds() { return pathEdgeIds.clone(); }
    }

    public record Analysis(List<State> states, List<Removal> removals,
                           Event demandEvent, Event edgeEvent) {
        public Analysis {
            states = List.copyOf(states);
            removals = List.copyOf(removals);
            if (states.isEmpty()) {
                throw new IllegalArgumentException("analysis needs its initial state");
            }
        }

        public State state(int edgeIndex) { return states.get(edgeIndex); }
    }

    /** Arrays indexed by vertex; component IDs are the smallest vertex in each component. */
    public record Snapshot(int[] componentIds, int[] componentSizes) {
        public Snapshot {
            Objects.requireNonNull(componentIds, "componentIds must not be null");
            Objects.requireNonNull(componentSizes, "componentSizes must not be null");
            if (componentIds.length != componentSizes.length) {
                throw new IllegalArgumentException("snapshot arrays must have equal lengths");
            }
            componentIds = componentIds.clone();
            componentSizes = componentSizes.clone();
        }

        @Override public int[] componentIds() { return componentIds.clone(); }
        @Override public int[] componentSizes() { return componentSizes.clone(); }
    }

    /** Reconstruct all edge counts using reverse Union-Find, in O((N+M) log N) time. */
    public static Analysis analyze(ActiveGraph finalGraph, List<Removal> removals) {
        Objects.requireNonNull(removals, "removals must not be null");
        List<Removal> history = List.copyOf(removals);
        int[][] endpoints = edges(finalGraph);
        int[] deletionOrder = validateHistory(finalGraph, history, endpoints);
        UnionFind components = finalComponents(finalGraph, endpoints);
        State[] states = new State[deletionOrder.length + 1];
        states[deletionOrder.length] = components.state(deletionOrder.length);
        for (int k = deletionOrder.length - 1; k >= 0; k--) {
            int[] edge = endpoints[deletionOrder[k]];
            components.union(edge[0], edge[1]);
            states[k] = components.state(k);
        }

        Removal demandRemoval = null;
        Removal edgeRemoval = null;
        int demandBefore = 0;
        int demandAfter = 0;
        int edgeBefore = 0;
        int maximumDemandDrop = -1;
        int maximumEdgeDrop = -1;
        int before = 0;
        for (Removal removal : history) {
            int after = before + removal.edgeIds.length;
            int demandDrop = states[before].largestClusterSize() - states[after].largestClusterSize();
            if (demandDrop > maximumDemandDrop) {
                maximumDemandDrop = demandDrop;
                demandRemoval = removal;
                demandBefore = before;
                demandAfter = after;
            }
            for (int k = before; k < after; k++) {
                int edgeDrop = states[k].largestClusterSize() - states[k + 1].largestClusterSize();
                if (edgeDrop > maximumEdgeDrop) {
                    maximumEdgeDrop = edgeDrop;
                    edgeRemoval = removal;
                    edgeBefore = k;
                }
            }
            before = after;
        }
        // Strict comparisons above retain the earliest deleted edge / accepted demand on ties.
        Event demandEvent = demandRemoval == null ? null
                : event("DEMAND", demandBefore, demandAfter, demandRemoval);
        Event edgeEvent = edgeRemoval == null ? null
                : event("EDGE", edgeBefore, edgeBefore + 1, edgeRemoval);
        return new Analysis(Arrays.asList(states), history, demandEvent, edgeEvent);
    }

    /** Rebuild only the requested component membership, without changing any active edge. */
    public static Snapshot snapshot(ActiveGraph finalGraph, Analysis analysis, int edgeIndex) {
        Objects.requireNonNull(analysis, "analysis must not be null");
        if (edgeIndex < 0 || edgeIndex >= analysis.states.size()) {
            throw new IllegalArgumentException("snapshot edge index is outside recorded history");
        }
        int[][] endpoints = edges(finalGraph);
        int[] deletionOrder = validateHistory(finalGraph, analysis.removals, endpoints);
        if (analysis.states.size() != deletionOrder.length + 1) {
            throw new IllegalArgumentException("analysis state count does not match history");
        }
        UnionFind components = finalComponents(finalGraph, endpoints);
        for (int k = deletionOrder.length - 1; k >= edgeIndex; k--) {
            int[] edge = endpoints[deletionOrder[k]];
            components.union(edge[0], edge[1]);
        }
        int[] ids = new int[finalGraph.vertexCount()];
        int[] sizes = new int[ids.length];
        for (int vertex = 0; vertex < ids.length; vertex++) {
            int root = components.find(vertex);
            ids[vertex] = components.minimumVertex[root];
            sizes[vertex] = components.size[root];
        }
        return new Snapshot(ids, sizes);
    }

    /** Full immutable topology: result[edge ID] is the canonical (smaller, larger) endpoint pair. */
    public static int[][] edges(ActiveGraph graph) {
        Objects.requireNonNull(graph, "graph must not be null");
        if (graph.vertexCount() < 1 || graph.initialEdgeCount() < 0) {
            throw new IllegalArgumentException("invalid graph size");
        }
        int[][] endpoints = new int[graph.initialEdgeCount()][2];
        int[] incidenceCount = new int[endpoints.length];
        for (int vertex = 0; vertex < graph.vertexCount(); vertex++) {
            for (int i = 0; i < graph.degree(vertex); i++) {
                int neighbor = graph.neighbor(vertex, i);
                int edgeId = graph.edgeId(vertex, i);
                if (neighbor < 0 || neighbor >= graph.vertexCount() || neighbor == vertex
                        || edgeId < 0 || edgeId >= endpoints.length) {
                    throw new IllegalArgumentException("invalid graph adjacency");
                }
                int first = Math.min(vertex, neighbor);
                int second = Math.max(vertex, neighbor);
                if (incidenceCount[edgeId] == 0) {
                    endpoints[edgeId][0] = first;
                    endpoints[edgeId][1] = second;
                } else if (endpoints[edgeId][0] != first || endpoints[edgeId][1] != second) {
                    throw new IllegalArgumentException("edge ID refers to inconsistent endpoints");
                }
                if (++incidenceCount[edgeId] > 2) {
                    throw new IllegalArgumentException("edge has more than two incidences");
                }
            }
        }
        for (int count : incidenceCount) {
            if (count != 2) {
                throw new IllegalArgumentException("each undirected edge needs two incidences");
            }
        }
        return endpoints;
    }

    private static int[] validateHistory(ActiveGraph graph, List<Removal> removals, int[][] edges) {
        boolean[] removed = new boolean[edges.length];
        int[] pathVisit = new int[graph.vertexCount()];
        List<Integer> order = new ArrayList<>();
        long previousDemand = 0;
        int requestNumber = 0;
        for (Removal removal : removals) {
            if (removal.demandIndex <= previousDemand || removal.source >= graph.vertexCount()
                    || removal.target >= graph.vertexCount()) {
                throw new IllegalArgumentException("demand indices must strictly increase and vertices exist");
            }
            previousDemand = removal.demandIndex;
            requestNumber++;
            int current = removal.source;
            pathVisit[current] = requestNumber;
            for (int edgeId : removal.edgeIds) {
                if (edgeId < 0 || edgeId >= edges.length || removed[edgeId]
                        || graph.isEdgeActive(edgeId)) {
                    throw new IllegalArgumentException("trace edges must be unique and inactive in final graph");
                }
                int[] edge = edges[edgeId];
                if (current != edge[0] && current != edge[1]) {
                    throw new IllegalArgumentException("path edges do not form a source-to-target path");
                }
                current = current == edge[0] ? edge[1] : edge[0];
                if (pathVisit[current] == requestNumber) {
                    throw new IllegalArgumentException("accepted shortest paths cannot revisit a vertex");
                }
                pathVisit[current] = requestNumber;
                removed[edgeId] = true;
                order.add(edgeId);
            }
            if (current != removal.target) {
                throw new IllegalArgumentException("path does not terminate at recorded target");
            }
        }
        for (int edgeId = 0; edgeId < edges.length; edgeId++) {
            if (removed[edgeId] == graph.isEdgeActive(edgeId)) {
                throw new IllegalArgumentException("trace must contain every final inactive edge exactly once");
            }
        }
        if (graph.removedEdgeCount() != order.size()
                || graph.remainingEdgeCount() != edges.length - order.size()) {
            throw new IllegalArgumentException("graph edge counters do not match trace");
        }
        return order.stream().mapToInt(Integer::intValue).toArray();
    }

    private static UnionFind finalComponents(ActiveGraph graph, int[][] edges) {
        UnionFind components = new UnionFind(graph.vertexCount());
        for (int edgeId = 0; edgeId < edges.length; edgeId++) {
            if (graph.isEdgeActive(edgeId)) {
                components.union(edges[edgeId][0], edges[edgeId][1]);
            }
        }
        return components;
    }

    private static Event event(String type, int before, int after, Removal removal) {
        return new Event(type, before, after, removal.demandIndex, removal.source,
                removal.target, removal.edgeIds.length, removal.edgeIds);
    }

    private static final class UnionFind {
        private final int[] parent;
        private final int[] size;
        private final int[] minimumVertex;
        private final TreeMap<Integer, Integer> sizeCounts = new TreeMap<>();
        private int componentCount;
        private long sumSizeSquared;

        UnionFind(int n) {
            parent = new int[n];
            size = new int[n];
            minimumVertex = new int[n];
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
                minimumVertex[i] = i;
            }
            componentCount = n;
            sumSizeSquared = n;
            sizeCounts.put(1, n);
        }

        int find(int vertex) {
            int root = vertex;
            while (parent[root] != root) { root = parent[root]; }
            while (parent[vertex] != vertex) {
                int next = parent[vertex];
                parent[vertex] = root;
                vertex = next;
            }
            return root;
        }

        void union(int first, int second) {
            int a = find(first);
            int b = find(second);
            if (a == b) { return; }
            if (size[a] < size[b]) { int temporary = a; a = b; b = temporary; }
            removeSize(size[a]);
            removeSize(size[b]);
            sumSizeSquared += 2L * size[a] * size[b];
            parent[b] = a;
            size[a] += size[b];
            minimumVertex[a] = Math.min(minimumVertex[a], minimumVertex[b]);
            sizeCounts.merge(size[a], 1, Integer::sum);
            componentCount--;
        }

        private void removeSize(int value) {
            int count = sizeCounts.get(value);
            if (count == 1) { sizeCounts.remove(value); }
            else { sizeCounts.put(value, count - 1); }
        }

        State state(int edgeIndex) {
            int[] top = new int[5];
            int rank = 0;
            for (Map.Entry<Integer, Integer> entry : sizeCounts.descendingMap().entrySet()) {
                for (int i = 0; i < entry.getValue() && rank < top.length; i++) {
                    top[rank++] = entry.getKey();
                }
                if (rank == top.length) { break; }
            }
            long denominator = parent.length - top[0];
            double mean = denominator == 0 ? Double.NaN
                    : (double) (sumSizeSquared - (long) top[0] * top[0]) / denominator;
            return new State(edgeIndex, top, componentCount, mean);
        }
    }
}
