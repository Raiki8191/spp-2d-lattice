package spp;

import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Independent graph and exact finite-torus checks for the production PBC model. */
class PeriodicLatticeTest {
    @TempDir Path temporary;

    @Test void defaultTopologyIsTheSimpleDegreeFourTorusIncludingOddL() {
        for (int L : new int[] {3, 4, 5, 8}) {
            SquareLattice graph = new SquareLattice(L);
            assertEquals(BoundaryCondition.PERIODIC, graph.boundaryCondition());
            assertEquals(L * L, graph.vertexCount());
            assertEquals(2 * L * L, graph.initialEdgeCount());
            Set<Long> pairs = new HashSet<>();
            int[] incidence = new int[graph.initialEdgeCount()];
            for (int vertex = 0; vertex < graph.vertexCount(); vertex++) {
                int row = vertex / L, col = vertex % L;
                Set<Integer> expected = Set.of(row * L + (col + 1) % L,
                        row * L + (col + L - 1) % L,
                        ((row + 1) % L) * L + col, ((row + L - 1) % L) * L + col);
                Set<Integer> actual = new HashSet<>();
                assertEquals(4, graph.degree(vertex));
                for (int i = 0; i < graph.degree(vertex); i++) {
                    int neighbor = graph.neighbor(vertex, i), edge = graph.edgeId(vertex, i);
                    assertNotEquals(vertex, neighbor);
                    assertTrue(actual.add(neighbor), "no duplicate neighbors");
                    assertTrue(graph.isEdgeActive(edge));
                    incidence[edge]++;
                    if (vertex < neighbor) assertTrue(pairs.add(pairKey(vertex, neighbor)));
                }
                assertEquals(expected, actual);
            }
            assertEquals(2 * L * L, pairs.size());
            for (int count : incidence) assertEquals(2, count);
            // Verifies that both incidences of an edge ID name the same pair.
            assertEquals(2 * L * L, FragmentationAnalysis.edges(graph).length);
            assertTrue(pairs.contains(pairKey(0, L - 1)));
            assertTrue(pairs.contains(pairKey(0, L * (L - 1))));
            assertFalse(pairs.contains(pairKey(0, L * L - 1)), "no diagonal wrap edge");
        }
        for (int L : new int[] {-1, 0, 1, 2}) {
            assertThrows(IllegalArgumentException.class, () -> new SquareLattice(L));
        }
        assertEquals(4, new SquareLattice(2, BoundaryCondition.OPEN).initialEdgeCount());
        assertThrows(IllegalArgumentException.class, () -> new SquareLattice(4, null));
        assertEquals("PBC", BoundaryCondition.PERIODIC.metadataName());
    }

    @Test void allPairDistancesMatchTorusMetricAndExactMeanForEvenL() {
        for (int L : new int[] {3, 4, 5, 6, 8}) {
            SquareLattice graph = new SquareLattice(L);
            ShortestPathFinder finder = new ShortestPathFinder(graph);
            long sum = 0;
            for (int source = 0; source < graph.vertexCount(); source++) {
                for (int target = 0; target < graph.vertexCount(); target++) {
                    if (source == target) continue;
                    int dr = Math.abs(source / L - target / L);
                    int dc = Math.abs(source % L - target % L);
                    int exact = Math.min(dr, L - dr) + Math.min(dc, L - dc);
                    ShortestPathResult result = finder.find(source, target, graph.vertexCount(),
                            new Random(1000L + source * graph.vertexCount() + target)).orElseThrow();
                    assertEquals(exact, result.distance());
                    assertEquals(exact, result.edgeIds().length);
                    if (exact > 1) assertTrue(finder.find(source, target, exact - 1,
                            new Random(1)).isEmpty());
                    sum += result.distance();
                }
            }
            double measured = (double) sum / (graph.vertexCount() * (graph.vertexCount() - 1));
            if (L % 2 == 0) assertEquals((double) L * L * L / (2 * (L * L - 1)), measured, 1e-14);
        }
    }

    @Test void deletedGraphsMatchIndependentBfsAndComponentEnumeration() {
        Random random = new Random(20261106L);
        for (int L : new int[] {3, 4, 5}) {
            for (int state = 0; state < 12; state++) {
                SquareLattice graph = new SquareLattice(L);
                boolean[][] adjacency = referenceTorus(L);
                int[][] endpoints = FragmentationAnalysis.edges(graph);
                for (int edge = 0; edge < endpoints.length; edge++) {
                    if (state == 1 || (state > 1 && random.nextBoolean())) {
                        graph.removeEdge(edge);
                        int u = endpoints[edge][0], v = endpoints[edge][1];
                        adjacency[u][v] = adjacency[v][u] = false;
                    }
                }
                assertArrayEquals(referenceComponents(adjacency),
                        new ClusterAnalyzer().analyze(graph).componentSizes());
                ShortestPathFinder finder = new ShortestPathFinder(graph);
                for (int source = 0; source < graph.vertexCount(); source++) {
                    int[] distances = referenceDistances(adjacency, source);
                    for (int target = 0; target < graph.vertexCount(); target++) {
                        if (source == target) continue;
                        for (int C : new int[] {1, 2, graph.vertexCount()}) {
                            var found = finder.find(source, target, C, random);
                            boolean accepted = distances[target] >= 0 && distances[target] <= C;
                            assertEquals(accepted, found.isPresent());
                            if (accepted) {
                                assertEquals(distances[target], found.orElseThrow().distance());
                                assertValidPath(graph, source, target, found.orElseThrow());
                            }
                        }
                    }
                }
            }
        }
    }

    @Test void everyCompleteShortestPathOnFourByFourTorusIsSampledUniformly() {
        SquareLattice graph = new SquareLattice(4);
        boolean[][] adjacency = referenceTorus(4);
        int[] distances = referenceDistances(adjacency, 10);
        Set<String> exactPaths = new HashSet<>();
        enumeratePaths(adjacency, distances, 0, 10, "0", exactPaths);
        assertEquals(24, exactPaths.size());
        Map<String, Integer> counts = new HashMap<>();
        ShortestPathFinder finder = new ShortestPathFinder(graph);
        Random random = new Random(442211L);
        int[][] endpoints = FragmentationAnalysis.edges(graph);
        for (int sample = 0; sample < 24_000; sample++) {
            var result = finder.find(0, 10, 4, random).orElseThrow();
            StringBuilder key = new StringBuilder("0");
            int current = 0;
            for (int edge : result.edgeIds()) {
                current = endpoints[edge][0] == current ? endpoints[edge][1] : endpoints[edge][0];
                key.append(',').append(current);
            }
            assertTrue(exactPaths.contains(key.toString()));
            counts.merge(key.toString(), 1, Integer::sum);
        }
        assertEquals(exactPaths, counts.keySet());
        for (int count : counts.values()) assertTrue(count > 800 && count < 1200,
                "each of24 complete paths has expected count1000; actual=" + count);
    }

    @Test void c1AcceptanceEnumerationAssignsExactlyTwoOrderedPairsToEveryActiveEdge() {
        for (int L : new int[] {3, 4}) {
            for (int state = 0; state < 3; state++) {
                SquareLattice template = new SquareLattice(L);
                int[][] endpoints = FragmentationAnalysis.edges(template);
                int[] selectedCounts = new int[endpoints.length];
                int accepted = 0;
                for (int source = 0; source < template.vertexCount(); source++) {
                    for (int target = 0; target < template.vertexCount(); target++) {
                        if (source == target) continue;
                        SquareLattice graph = new SquareLattice(L);
                        for (int edge = 0; edge < endpoints.length; edge++) {
                            if ((state == 1 && edge % 3 == 0) || state == 2) graph.removeEdge(edge);
                        }
                        int before = graph.removedEdgeCount();
                        int[] observed = {-1};
                        SPPSimulator simulator = new SPPSimulator(graph, 1, new Random(1), new Random(2),
                                (t, u, v, path) -> observed[0] = path.edgeIds()[0]);
                        var result = simulator.processRequest(source, target);
                        boolean expected = false;
                        for (int edge = 0; edge < endpoints.length; edge++) {
                            if (pairKey(source, target) == pairKey(endpoints[edge][0], endpoints[edge][1])
                                    && !(state == 1 && edge % 3 == 0) && state != 2) expected = true;
                        }
                        assertEquals(expected, result.accepted());
                        assertEquals(before + (expected ? 1 : 0), graph.removedEdgeCount());
                        if (expected) {
                            accepted++;
                            assertEquals(1, result.pathLength());
                            selectedCounts[observed[0]]++;
                        }
                    }
                }
                int activeEdges = 0;
                for (int edge = 0; edge < endpoints.length; edge++) {
                    boolean active = !(state == 1 && edge % 3 == 0) && state != 2;
                    assertEquals(active ? 2 : 0, selectedCounts[edge]);
                    if (active) activeEdges++;
                }
                assertEquals(2 * activeEdges, accepted);
            }
        }
    }

    @Test void c1RequestAndEdgeReconstructionCoincideAndRejectionsHaveNoStateChange() {
        SquareLattice graph = new SquareLattice(4);
        List<FragmentationAnalysis.Removal> history = new ArrayList<>();
        SPPSimulator simulator = new SPPSimulator(graph, 1, new Random(71), new Random(72),
                (t, u, v, path) -> history.add(new FragmentationAnalysis.Removal(t, u, v, path.edgeIds())));
        ClusterAnalyzer analyzer = new ClusterAnalyzer();
        while (graph.remainingEdgeCount() > 0 && simulator.getStep() < 20_000) {
            int before = graph.removedEdgeCount();
            int[] componentsBefore = analyzer.analyze(graph).componentSizes();
            var result = simulator.step();
            assertEquals(result.accepted() ? 1 : 0, graph.removedEdgeCount() - before);
            if (!result.accepted()) assertArrayEquals(componentsBefore, analyzer.analyze(graph).componentSizes());
        }
        assertEquals(0, graph.remainingEdgeCount());
        assertTrue(simulator.getRejectedRequests() > 0);
        assertEquals(graph.initialEdgeCount(), simulator.getAcceptedRequests());
        var analysis = FragmentationAnalysis.analyze(graph, history);
        var demand = analysis.demandEvent(); var edge = analysis.edgeEvent();
        assertEquals(demand.beforeEdgeIndex(), edge.beforeEdgeIndex());
        assertEquals(demand.afterEdgeIndex(), edge.afterEdgeIndex());
        assertEquals(demand.demandIndex(), edge.demandIndex());
        for (var removal : history) assertEquals(1, removal.edgeIds().length);
        assertEquals(graph.initialEdgeCount() + 1, analysis.states().size());
    }

    @Test void pbcRunnerRecordsBoundaryCountsAndSeedsAndRefusesAnyOverwrite() throws IOException {
        SPPConfig config = new SPPConfig(4, 16, 1, 80, 1, MeasurementMode.ACCEPTED_REQUEST,
                RunStopMode.MAX_STEPS_OR_ALL_EDGES, true, BoundaryCondition.PERIODIC,
                Long.MAX_VALUE - 3, temporary.resolve("batch"));
        SPPExperimentRunner runner = new SPPExperimentRunner(config);
        runner.run();
        String metadata = Files.readString(runner.metadataPath(), StandardCharsets.UTF_8);
        assertTrue(metadata.contains("\"boundary_condition\": \"PBC\""));
        assertTrue(metadata.contains("\"node_count\": 16"));
        assertTrue(metadata.contains("\"edge_count\": 32"));
        assertTrue(metadata.contains("\"base_seed\": \"" + config.baseSeed() + "\""));
        assertTrue(metadata.contains("\"started_at_utc\""));
        byte[] original = Files.readAllBytes(runner.outputPath());
        assertThrows(IOException.class, runner::run);
        assertArrayEquals(original, Files.readAllBytes(runner.outputPath()));
        List<String> rows = Files.readAllLines(runner.outputPath());
        assertEquals(CsvWriter.HEADER, rows.getFirst());
        for (String row : rows.subList(1, rows.size())) {
            String[] values = row.split(",");
            assertEquals(32L, Long.parseLong(values[4]) + Long.parseLong(values[5]));
            assertEquals(Double.parseDouble(values[4]) / 32.0, Double.parseDouble(values[6]));
        }
        Path occupiedRoot = temporary.resolve("occupied");
        SPPConfig occupied = new SPPConfig(4, 1, 1, 1, 1, BoundaryCondition.PERIODIC, 42, occupiedRoot);
        Path oldPath = SPPExperimentRunner.resultPath(occupied);
        Files.createDirectories(oldPath.getParent()); Files.writeString(oldPath, "unclassified old data");
        assertThrows(IOException.class, () -> new SPPExperimentRunner(occupied).run());
        assertEquals("unclassified old data", Files.readString(oldPath));
    }

    @Test void pbcResultAndConfigRejectOpenCountsAndSmallTori() {
        assertThrows(IllegalArgumentException.class, () -> new SPPConfig(2, 1, 1, 0, 1,
                BoundaryCondition.PERIODIC, 1, temporary));
        SquareLattice graph = new SquareLattice(4);
        SPPSimulator simulator = new SPPSimulator(graph, 16, new Random(1), new Random(2));
        var result = SPPResult.capture(0, 4, 16, 1, graph, simulator,
                new ClusterAnalyzer().analyze(graph));
        assertEquals(BoundaryCondition.PERIODIC, result.boundaryCondition());
        assertEquals(32, result.remainingEdges());
        assertThrows(IllegalArgumentException.class, () -> new SPPResult(0, 4, 16, 0,
                0, 24, 0, 16, 1, 0, 0, 0, 0, 1, BoundaryCondition.PERIODIC));
        for (SPPSweepPlan plan : List.of(SPPPilot.createPlan(8, temporary),
                SPPScalingBenchmark.createPlan(24, temporary),
                SPPScalingV1.createPlan(8, new int[] {1, 2}, 1, false, temporary),
                ShortestPathPercolation.createSmokeSweepPlan())) {
            assertEquals(BoundaryCondition.PERIODIC, plan.boundaryCondition());
        }
    }

    @Test void manifestsSeparateBoundariesAndPresetsHavePbcMetadataWithoutRunningLargeL() throws IOException {
        Path root = temporary.resolve("manifest");
        SPPSweepPlan periodic = new SPPSweepPlan(new int[] {4}, new int[] {1}, false,
                1, 1, 1, MeasurementMode.ACCEPTED_REQUEST, BoundaryCondition.PERIODIC, 42, root);
        SPPSweepPlan open = new SPPSweepPlan(new int[] {4}, new int[] {2}, false,
                1, 1, 1, MeasurementMode.ACCEPTED_REQUEST, BoundaryCondition.OPEN, 42, root);
        assertThrows(IllegalArgumentException.class, () -> SweepManifestWriter.writePlans(root, List.of(periodic, open)));
        Path manifest = SweepManifestWriter.write(periodic);
        String contents = Files.readString(manifest);
        assertTrue(contents.contains("boundary_condition,node_count,edge_count"));
        assertTrue(contents.contains(",PBC,16,32"));
        assertThrows(IOException.class, () -> SweepManifestWriter.write(periodic));
        for (var stage : List.of(SPPUnboundedL192.benchmarkStage(), SPPUnboundedL256.pilotStage(),
                SPPUnboundedL320.benchmarkStage(), SPPUnboundedL384.pilotStage())) {
            // Construction only: no simulation at these sizes is executed in tests.
            assertEquals(BoundaryCondition.PERIODIC, stage.boundaryCondition());
            assertTrue(stage.outputDirectory().startsWith(Path.of("out", "pbc")));
        }
    }

    @Test void smallPbcStageResumesCompletedShardsAndRejectsUnclassifiedOrChangedBoundary() throws IOException {
        Path root = temporary.resolve("small-stage");
        var stage = new SPPUnboundedL192.Stage("small-PBC", 4, 1, 9731, 1.0,
                root, BoundaryCondition.PERIODIC);
        try (var output = new java.io.PrintStream(java.io.OutputStream.nullOutputStream())) {
            SPPUnboundedL192.run(stage, output);
            Path result = SPPUnboundedL192.shardDirectory(stage, 0).resolve("L=4/C=16/results.csv");
            byte[] original = Files.readAllBytes(result);
            SPPUnboundedL192.run(stage, output);
            assertArrayEquals(original, Files.readAllBytes(result));
            Path metadata = root.resolve("stage_metadata.json");
            Files.writeString(metadata, Files.readString(metadata).replace("PBC", "OBC"));
            assertThrows(IOException.class, () -> SPPUnboundedL192.run(stage, output));
            Path unknown = temporary.resolve("unclassified-stage");
            Files.createDirectories(unknown); Files.writeString(unknown.resolve("old.csv"), "old data");
            var unknownStage = new SPPUnboundedL192.Stage("unknown", 4, 1, 1, 1,
                    unknown, BoundaryCondition.PERIODIC);
            assertThrows(IOException.class, () -> SPPUnboundedL192.run(unknownStage, output));
            assertEquals("old data", Files.readString(unknown.resolve("old.csv")));
        }
    }

    private static long pairKey(int first, int second) {
        return ((long) Math.min(first, second) << 32) | Integer.toUnsignedLong(Math.max(first, second));
    }

    private static boolean[][] referenceTorus(int L) {
        boolean[][] adjacency = new boolean[L * L][L * L];
        for (int u = 0; u < L * L; u++) for (int v = 0; v < L * L; v++) {
            int dr = Math.abs(u / L - v / L), dc = Math.abs(u % L - v % L);
            adjacency[u][v] = Math.min(dr, L - dr) + Math.min(dc, L - dc) == 1;
        }
        return adjacency;
    }

    private static int[] referenceDistances(boolean[][] adjacency, int source) {
        int[] distance = new int[adjacency.length]; Arrays.fill(distance, -1);
        ArrayDeque<Integer> queue = new ArrayDeque<>(); queue.add(source); distance[source] = 0;
        while (!queue.isEmpty()) {
            int u = queue.remove();
            for (int v = 0; v < adjacency.length; v++) if (adjacency[u][v] && distance[v] < 0) {
                distance[v] = distance[u] + 1; queue.add(v);
            }
        }
        return distance;
    }

    private static int[] referenceComponents(boolean[][] adjacency) {
        boolean[] visited = new boolean[adjacency.length]; List<Integer> sizes = new ArrayList<>();
        for (int start = 0; start < adjacency.length; start++) if (!visited[start]) {
            int count = 0; int[] distances = referenceDistances(adjacency, start);
            for (int v = 0; v < adjacency.length; v++) if (distances[v] >= 0) { visited[v] = true; count++; }
            sizes.add(count);
        }
        return sizes.stream().sorted(Comparator.reverseOrder()).mapToInt(Integer::intValue).toArray();
    }

    private static void assertValidPath(SquareLattice graph, int source, int target, ShortestPathResult path) {
        int[][] endpoints = FragmentationAnalysis.edges(graph); int current = source;
        Set<Integer> visited = new HashSet<>(); visited.add(source);
        for (int edge : path.edgeIds()) {
            assertTrue(graph.isEdgeActive(edge));
            assertTrue(endpoints[edge][0] == current || endpoints[edge][1] == current);
            current = endpoints[edge][0] == current ? endpoints[edge][1] : endpoints[edge][0];
            assertTrue(visited.add(current));
        }
        assertEquals(target, current);
    }

    private static void enumeratePaths(boolean[][] adjacency, int[] distances, int current,
            int target, String prefix, Set<String> paths) {
        if (current == target) { paths.add(prefix); return; }
        for (int next = 0; next < adjacency.length; next++) {
            if (adjacency[current][next] && distances[next] == distances[current] - 1)
                enumeratePaths(adjacency, distances, next, target, prefix + "," + next, paths);
        }
    }
}
