import spp.RewiredTorus;

class Reference {
    public static void main(String[] args) {
        var sample = RewiredTorus.generate(4, 0, 42L);
        var graph = sample.graph();
        var original = sample.originalEdges();
        var types = sample.typeB();
        System.out.println("edge_id,original_source,original_target,source,target,type");
        for (int e = 0; e < graph.initialEdgeCount(); e++) {
            System.out.printf("%d,%d,%d,%d,%d,%s%n", e, original[e][0], original[e][1],
                    graph.edgeSource(e), graph.edgeTarget(e), types[e] ? "B" : "A");
        }
    }
}
