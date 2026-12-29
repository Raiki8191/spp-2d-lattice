package spp;

import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ComparisonExperimentTest {
    @TempDir Path temporary;

    @Test void validatesConfigurationAndDryRunDoesNotCreateAnything() throws IOException {
        Path target = temporary.resolve("dry-run");
        execute("--graph", "er", "--N", "16384", "--dry-run", "--output", target.toString());
        assertFalse(Files.exists(target));
        assertEquals(9, ComparisonConfig.parse(new String[] {"--L", "3", "--output", target.toString()}).N());
        assertEquals(16, ComparisonConfig.parse(new String[] {"--N", "16", "--C", "N", "--output", target.toString()}).C());
        for (String[] args : List.of(
                new String[] {"--L", "2"}, new String[] {"--N", "15"}, new String[] {"--N", "9", "--L", "4"}, new String[] {"--N", "9", "--L", "0"},
                new String[] {"--graph", "er", "--L", "3"},
                new String[] {"--snapshots", "yes"}, new String[] {"--interval", "0"},
                new String[] {"--stop", "largest-fraction"}, new String[] {"--p-stop", "0.8"},
                new String[] {"--graph", "er", "--N", "4", "--kbar", "NaN"},
                new String[] {"--seed", "1", "--seed", "2"}, new String[] {"--unknown", "x"})) {
            List<String> options = new ArrayList<>(Arrays.asList(args));
            options.addAll(List.of("--output", target.toString()));
            assertThrows(IllegalArgumentException.class, () -> ComparisonConfig.parse(options.toArray(String[]::new)), options.toString());
        }
        ByteArrayOutputStream help = new ByteArrayOutputStream();
        ComparisonExperiment.execute(new String[] {"--help"}, new PrintStream(help));
        assertTrue(help.toString(StandardCharsets.UTF_8).contains("--dry-run"));
    }

    @Test void erMultipleRunsCsvAndSnapshotsMatchIndependentBfs() throws Exception {
        Path directory = temporary.resolve("er");
        execute("--graph", "er", "--N", "16", "--runs", "2", "--interval", "3", "--max-steps", "20000", "--output", directory.toString());
        assertTrue(Files.exists(directory.resolve(".complete")));
        List<Map<String,String>> summary = read(directory, "summary.csv");
        assertEquals(2, summary.size());
        for (int run = 0; run < 2; run++) {
            Map<String,String> row = summary.get(run);
            assertEquals(SeedUtils.runSeed(42, run), Long.parseLong(row.get("seed")));
            assertEquals(32, integer(row,"initial_edges"));
            assertEquals("ALL_EDGES_REMOVED", row.get("termination_reason"));
            assertEquals(integer(row,"final_demand"), integer(row,"accepted_requests") + integer(row,"rejected_requests"));
            assertEquals("true", row.get("full_deletion_observed"));
        }
        for (Map<String,String> state : read(directory, "trajectory.csv")) {
            int[] labels = referenceLabels(directory, integer(state,"realization_id"), integer(state,"edge_index"), 16);
            int[] counts = componentCounts(labels);
            assertEquals((double) counts[0] / 16, Double.parseDouble(state.get("P")));
            for (int rank = 0; rank < 5; rank++) assertEquals(rank < counts.length ? counts[rank] : 0, integer(state,"s"+(rank+1)));
            assertEquals(counts.length, integer(state,"component_count"));
            if (counts.length == 1) { assertEquals("", state.get("S")); assertEquals("false", state.get("S_defined")); }
            else {
                double numerator = 0; int denominator = 0;
                for (int i = 1; i < counts.length; i++) { numerator += counts[i] * counts[i]; denominator += counts[i]; }
                assertEquals(numerator / denominator, Double.parseDouble(state.get("S")));
            }
        }
        for (Map<String,String> snapshot : read(directory, "snapshots.csv")) {
            int[] labels = referenceLabels(directory, integer(snapshot,"realization_id"), integer(snapshot,"edge_index"), 16);
            int vertex = integer(snapshot,"vertex_id");
            assertEquals(labels[vertex], integer(snapshot,"component_id"));
            assertEquals(Arrays.stream(labels).filter(id -> id == labels[vertex]).count(), integer(snapshot,"component_size"));
            assertEquals("", snapshot.get("row"));
        }
        List<Map<String,String>> paths = read(directory,"event_paths.csv");
        for (int run = 0; run < 2; run++) {
            int currentRun = run;
            assertEquals(1, paths.stream().filter(r -> integer(r,"realization_id") == currentRun && r.get("event_type").equals("EDGE") && r.get("is_event_edge").equals("true")).count());
        }
        for (Map<String,String> event : read(directory,"events.csv")) {
            assertEquals(Double.parseDouble(event.get("P_before")) - Double.parseDouble(event.get("P_after")), Double.parseDouble(event.get("delta_P")));
            assertEquals(integer(event,"edge_index_before") / 32.0, Double.parseDouble(event.get("p_before")));
            assertEquals(integer(event,"edge_index") / 32.0, Double.parseDouble(event.get("p_after")));
            if (event.get("event_type").equals("EDGE")) assertEquals(1, integer(event,"edge_index") - integer(event,"edge_index_before"));
        }
        assertEquals(EdgeRemovalTraceWriter.HEADER, Files.readAllLines(directory.resolve("edge_removals.csv")).getFirst());
        byte[] original = Files.readAllBytes(directory.resolve("summary.csv"));
        assertThrows(IOException.class, () -> execute("--output", directory.toString()));
        assertArrayEquals(original, Files.readAllBytes(directory.resolve("summary.csv")));
    }

    @Test void thinningAndSnapshotsDoNotChangeSimulationOrEventsAndCoreCsvMatches() throws Exception {
        Path dense = temporary.resolve("dense"), thin = temporary.resolve("thin"), legacy = temporary.resolve("legacy");
        execute("--graph","lattice","--L","4","--C","16","--max-steps","2000","--output",dense.toString(),"--snapshots","false");
        execute("--graph","lattice","--L","4","--C","16","--max-steps","2000","--interval","9","--output",thin.toString());
        for (String name : List.of("events.csv","event_components.csv","edge_removals.csv","rank_maxima.csv","topology.csv","event_paths.csv"))
            assertArrayEquals(Files.readAllBytes(dense.resolve(name)), Files.readAllBytes(thin.resolve(name)), name);
        assertTrue(read(dense,"trajectory.csv").size() > read(thin,"trajectory.csv").size());
        assertTrue(read(dense,"snapshots.csv").isEmpty());
        for (Map<String,String> row : read(thin,"snapshots.csv")) {
            assertEquals(integer(row,"vertex_id") / 4, integer(row,"row"));
            assertEquals(integer(row,"vertex_id") % 4, integer(row,"column"));
        }
        SPPConfig oldConfig = new SPPConfig(4,16,1,2000,1,MeasurementMode.ACCEPTED_REQUEST,
                RunStopMode.MAX_STEPS_OR_ALL_EDGES,1.0,true,BoundaryCondition.PERIODIC,42,legacy);
        SPPExperimentRunner old = new SPPExperimentRunner(oldConfig);
        old.run();
        assertArrayEquals(Files.readAllBytes(dense.resolve("edge_removals.csv")), Files.readAllBytes(old.edgeTracePath()));
        assertEquals(CsvWriter.HEADER, Files.readAllLines(old.outputPath()).getFirst());
    }

    @Test void c1EventsCoincideAndTruncationAndEmptyGraphsAreExplicit() throws Exception {
        Path c1 = temporary.resolve("c1"), truncated = temporary.resolve("truncated"), empty = temporary.resolve("empty");
        execute("--L","3","--C","1","--max-steps","1000","--output",c1.toString());
        List<Map<String,String>> events = read(c1,"events.csv");
        for (String key : List.of("delta_P","p_before","p_after","P_before","P_after","demand_index","edge_index","path_length"))
            assertEquals(events.get(0).get(key), events.get(1).get(key));
        execute("--L","4","--max-steps","1","--output",truncated.toString());
        Map<String,String> end = read(truncated,"summary.csv").getFirst();
        assertEquals("MAX_STEPS", end.get("termination_reason")); assertEquals("false",end.get("full_deletion_observed"));
        execute("--graph","er","--N","8","--kbar","0","--output",empty.toString());
        Map<String,String> zero = read(empty,"summary.csv").getFirst();
        assertEquals(0.125, Double.parseDouble(zero.get("P0")));
        assertEquals("false",zero.get("demand_event_available"));
        assertEquals("0.0",zero.get("max_delta_P_demand")); assertEquals("",zero.get("p_at_max_demand_drop"));
        assertTrue(read(empty,"events.csv").isEmpty());
    }

    @Test void stopRulesEndAtWholeRequestBoundaries() throws Exception {
        Path removed = temporary.resolve("removed"), largest = temporary.resolve("largest");
        execute("--L","4","--stop","removed-fraction","--p-stop","0.2","--max-steps","1000","--output",removed.toString());
        Map<String,String> r = read(removed,"summary.csv").getFirst();
        assertEquals("REMOVED_FRACTION",r.get("termination_reason")); assertTrue(Double.parseDouble(r.get("final_p")) >= 0.2);
        List<Map<String,String>> trace = read(removed,"edge_removals.csv");
        Map<String,String> last = trace.getLast();
        assertEquals(integer(last,"path_length") - 1, integer(last,"edge_index_in_request"));
        execute("--L","4","--stop","largest-fraction","--P-stop","0.5","--max-steps","1000","--output",largest.toString());
        Map<String,String> l = read(largest,"summary.csv").getFirst();
        assertEquals("LARGEST_FRACTION",l.get("termination_reason")); assertTrue(Double.parseDouble(l.get("final_P")) <= 0.5);
    }

    @Test void fixedLatticeTraceMatchesPreChangeHeadFingerprint() throws Exception {
        // Independently captured by compiling these classes from git HEAD 5be63a1 before this change.
        SquareLattice graph = new SquareLattice(6, BoundaryCondition.OPEN); StringBuilder text = new StringBuilder(); long seed = SeedUtils.runSeed(42,0);
        SPPSimulator simulator = new SPPSimulator(graph,36,new Random(SeedUtils.pairSeed(seed)),new Random(SeedUtils.pathSeed(seed)),
                (t,u,v,p) -> text.append(t).append(":").append(u).append(":").append(v).append(":").append(Arrays.toString(p.edgeIds())).append("\n"));
        for (int i = 0; i < 250; i++) simulator.step();
        assertEquals("f0b2c5bcfeb68c27c282319df7572cfd6353a942b148ded3fd38f3817e8696e7", HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.toString().getBytes(StandardCharsets.UTF_8))));
        assertEquals(13,simulator.getAcceptedRequests()); assertEquals(237,simulator.getRejectedRequests()); assertEquals(50,graph.removedEdgeCount());
    }

    private void execute(String... args) throws IOException {
        ComparisonExperiment.execute(args, new PrintStream(new ByteArrayOutputStream()));
    }
    private static List<Map<String,String>> read(Path directory, String name) throws IOException {
        List<String> lines = Files.readAllLines(directory.resolve(name),StandardCharsets.UTF_8);
        String[] header = lines.getFirst().split(",",-1); List<Map<String,String>> result = new ArrayList<>();
        for (String line : lines.subList(1,lines.size())) {
            String[] values = line.split(",",-1); assertEquals(header.length,values.length,name);
            Map<String,String> row = new LinkedHashMap<>(); for (int i = 0; i < header.length; i++) row.put(header[i],values[i]); result.add(row);
        }
        return result;
    }
    private static int integer(Map<String,String> row, String key) { return Integer.parseInt(row.get(key)); }
    private static int[] componentCounts(int[] labels) {
        Map<Integer,Integer> counts = new HashMap<>(); for (int label : labels) counts.merge(label,1,Integer::sum);
        return counts.values().stream().sorted(Comparator.reverseOrder()).mapToInt(Integer::intValue).toArray();
    }
    private static int[] referenceLabels(Path directory, int run, int k, int n) throws IOException {
        Set<Integer> removed = new HashSet<>();
        for (Map<String,String> edge : read(directory,"edge_removals.csv")) if (integer(edge,"run") == run && integer(edge,"edge_order") < k) removed.add(integer(edge,"edge_id"));
        List<List<Integer>> adjacency = new ArrayList<>(); for (int i=0;i<n;i++) adjacency.add(new ArrayList<>());
        for (Map<String,String> edge : read(directory,"topology.csv")) if (integer(edge,"realization_id") == run && !removed.contains(integer(edge,"edge_id"))) {
            int u=integer(edge,"source"),v=integer(edge,"target"); adjacency.get(u).add(v); adjacency.get(v).add(u);
        }
        int[] labels = new int[n]; Arrays.fill(labels,-1);
        for (int start=0;start<n;start++) if (labels[start]<0) {
            ArrayDeque<Integer> queue = new ArrayDeque<>(); queue.add(start); labels[start]=start;
            while (!queue.isEmpty()) for (int vertex : adjacency.get(queue.remove())) if (labels[vertex]<0) { labels[vertex]=start; queue.add(vertex); }
        }
        return labels;
    }
}
