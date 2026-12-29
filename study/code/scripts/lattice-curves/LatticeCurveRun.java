package spp;

import java.io.BufferedWriter;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.zip.GZIPOutputStream;
import spp.FragmentationAnalysis.Analysis;
import spp.FragmentationAnalysis.Removal;
import spp.FragmentationAnalysis.State;

/** Isolated request-state adapter: never writes to an existing attempt directory. */
public final class LatticeCurveRun {
    public static final String SCHEMA = "lattice-curves-v1";
    private LatticeCurveRun() {}

    private static void retiredEntryPoint() {
        throw new UnsupportedOperationException("Historical OBC runner retired; use spp.PBCExperiment via scripts/run-pbc-experiment.ps1");
    }

    public static void main(String[] args) throws Exception {
        Locale.setDefault(Locale.ROOT);
        if (args.length == 1 && args[0].equals("--fingerprint")) {
            System.out.println(implementationHash()); return;
        }
        retiredEntryPoint();
        if (args.length != 8) throw new IllegalArgumentException(
                "L budget run_id seed p_stop original|exact-local max_seconds NEW_output");
        int l = Integer.parseInt(args[0]);
        String budget = args[1];
        int n = Math.multiplyExact(l, l);
        int c = budget.equals("N") ? n : Integer.parseInt(budget);
        int run = Integer.parseInt(args[2]);
        long seed = Long.parseLong(args[3]);
        double pStop = Double.parseDouble(args[4]);
        String engine = args[5];
        double limit = Double.parseDouble(args[6]);
        Path output = Path.of(args[7]).toAbsolutePath().normalize();
        if (l < 2 || run < 0 || !List.of("1", "2", "N").contains(budget)
                || !Double.isFinite(pStop) || pStop <= 0 || pStop > 1
                || !Double.isFinite(limit) || limit < 0
                || !List.of("original", "exact-local").contains(engine)
                || (engine.equals("exact-local") && c > 2)) {
            throw new IllegalArgumentException("invalid run configuration");
        }
        if (Files.exists(output)) throw new IOException("refuse existing output: " + output);
        Files.createDirectories(output.getParent());
        Files.createDirectory(output);
        try {
            execute(l, n, c, budget, run, seed, pStop, engine, limit, output);
        } catch (Exception | Error error) {
            Files.writeString(output.resolve("error.txt"), error.toString() + "\n",
                    StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
            throw error;
        }
    }

    static void execute(int l, int n, int c, String budget, int run, long seed,
                        double pStop, String engine, double limit, Path output) throws Exception {
        long start = System.nanoTime();
        long waitSeed = SeedUtils.mix64(seed ^ 0x574149545F535452L);
        Map<String, Object> meta = new LinkedHashMap<>();
        meta.put("schema", SCHEMA); meta.put("L", l); meta.put("N", n); meta.put("C", c);
        meta.put("budget", budget); meta.put("run_id", run); meta.put("seed", Long.toString(seed));
        meta.put("pair_seed", Long.toString(SeedUtils.pairSeed(seed)));
        meta.put("path_seed", Long.toString(SeedUtils.pathSeed(seed)));
        meta.put("wait_seed", Long.toString(waitSeed)); meta.put("p_stop", pStop);
        meta.put("engine", engine); meta.put("implementation_sha256", implementationHash());
        meta.put("java_version", System.getProperty("java.version"));
        meta.put("started_at_utc", Instant.now().toString()); meta.put("time_limit_seconds", limit);
        meta.put("boundary", "OPEN");
        meta.put("state_convention", "last completed request at p_j<=p; right-continuous hold");
        meta.put("S_convention", "exclude exactly one largest; null if N-s1=0");
        writeJson(output.resolve("metadata.json"), meta);

        SquareLattice graph = new SquareLattice(l, BoundaryCondition.OPEN);
        List<Removal> history = new ArrayList<>();
        long t = 0, accepted = 0, iterations = 0;
        String reason = "TIME_LIMIT";
        Memory memory = new Memory();
        try (BufferedWriter trace = gzip(output.resolve("removals.csv.gz"));
             BufferedWriter progress = writer(output.resolve("progress.csv"))) {
            trace.write("accepted_index,t,source,target,path_length,edge_ids\n");
            progress.write("phase,wall_seconds,t,accepted_requests,removed_edges,p,cpu_seconds,heap_used_bytes\n");
            SPPSimulator original = engine.equals("original") ? new SPPSimulator(graph, c,
                    new Random(SeedUtils.pairSeed(seed)), new Random(SeedUtils.pathSeed(seed)),
                    (time, source, target, path) -> history.add(new Removal(time, source, target, path.edgeIds()))) : null;
            ExactLocalRequests local = engine.equals("exact-local") ? new ExactLocalRequests(graph, c,
                    new Random(SeedUtils.pairSeed(seed)), new Random(SeedUtils.pathSeed(seed)),
                    new Random(waitSeed)) : null;
            progress(progress, "simulation", start, t, accepted, graph, memory);
            double nextLog = 2.0, nextP = 0.05;
            while (graph.remainingEdgeCount() > 0) {
                if ((iterations++ & 15) == 0 && limit > 0 && seconds(start) >= limit) break;
                boolean didAccept;
                if (original != null) {
                    didAccept = original.step().accepted();
                    t = original.getStep();
                    accepted = original.getAcceptedRequests();
                } else {
                    ExactLocalRequests.Event event = local.next();
                    t = Math.addExact(t, event.requestIncrement());
                    accepted++;
                    history.add(new Removal(t, event.source(), event.target(), event.path().edgeIds()));
                    didAccept = true;
                }
                if (didAccept) writeRemoval(trace, accepted, history.get(history.size() - 1));
                double p = (double) graph.removedEdgeCount() / graph.initialEdgeCount();
                if (p >= pStop) { reason = "P_STOP"; break; }
                if ((iterations & 1023) == 0 || didAccept && p >= nextP) {
                    double elapsed = seconds(start);
                    if (elapsed >= nextLog || p >= nextP) {
                        progress(progress, "simulation", start, t, accepted, graph, memory);
                        trace.flush();
                        nextLog = elapsed + 2;
                        nextP = Math.floor(p * 20 + 1) / 20;
                    }
                }
            }
            if (graph.remainingEdgeCount() == 0) reason = "ALL_EDGES_REMOVED";
            progress(progress, "reconstruction", start, t, accepted, graph, memory);
            double simulationSeconds = seconds(start);
            // Reverse UF restores every edge state exactly. Only full-request endpoints are exported.
            Analysis analysis = FragmentationAnalysis.analyze(graph, history);
            memory.sample();
            try (BufferedWriter trajectory = gzip(output.resolve("trajectory.csv.gz"))) {
                trajectory.write("t,accepted_requests,removed_edges,p,s1,P,S,S_defined\n");
                writeState(trajectory, 0, 0, analysis.state(0), n, graph.initialEdgeCount());
                int k = 0;
                long a = 0;
                for (Removal removal : history) {
                    k += removal.edgeIds().length;
                    writeState(trajectory, removal.demandIndex(), ++a, analysis.state(k), n, graph.initialEdgeCount());
                }
            }
            State last = analysis.state(graph.removedEdgeCount());
            Map<String, Object> summary = new LinkedHashMap<>(meta);
            boolean complete = reason.equals("P_STOP") || reason.equals("ALL_EDGES_REMOVED");
            summary.put("completed", complete); summary.put("termination_reason", reason);
            summary.put("full_deletion_observed", graph.remainingEdgeCount() == 0);
            summary.put("t", t); summary.put("accepted_requests", accepted);
            summary.put("rejected_requests", t - accepted);
            summary.put("removed_edges", graph.removedEdgeCount()); summary.put("E1", graph.initialEdgeCount());
            summary.put("final_p", (double) graph.removedEdgeCount() / graph.initialEdgeCount());
            summary.put("P", last.P(n)); summary.put("S", last.meanClusterSize());
            var event = analysis.demandEvent();
            State before = event == null ? last : analysis.state(event.beforeEdgeIndex());
            State after = event == null ? last : analysis.state(event.afterEdgeIndex());
            int loss = before.largestClusterSize() - after.largestClusterSize();
            summary.put("max_drop_vertices", loss); summary.put("max_delta_P", (double) loss / n);
            summary.put("max_drop_t", event == null ? 0 : event.demandIndex());
            summary.put("p_before", (double) before.edgeIndex() / graph.initialEdgeCount());
            summary.put("p_after", (double) after.edgeIndex() / graph.initialEdgeCount());
            summary.put("s1_before", before.largestClusterSize()); summary.put("s1_after", after.largestClusterSize());
            summary.put("S_before", before.meanClusterSize()); summary.put("S_after", after.meanClusterSize());
            summary.put("maximum_scope", "observed interval maximum single-request drop");
            summary.put("simulation_seconds", simulationSeconds);
            summary.put("analysis_seconds", seconds(start) - simulationSeconds);
            summary.put("wall_seconds", seconds(start)); summary.put("cpu_seconds", cpuSeconds());
            memory.sample(); summary.put("peak_heap_bytes", memory.maximum);
            summary.put("heap_metric", "maximum sampled heap used; not process RSS");
            summary.put("peak_memory_pool_bytes", ManagementFactory.getMemoryPoolMXBeans().stream()
                    .filter(pool -> pool.getType() == java.lang.management.MemoryType.HEAP)
                    .mapToLong(pool -> pool.getPeakUsage().getUsed()).sum());
            summary.put("finished_at_utc", Instant.now().toString());
            writeJson(output.resolve("summary.json"), summary);
            progress(progress, "finished", start, t, accepted, graph, memory);
            System.out.printf("reason=%s completed=%s p=%.12f t=%d accepted=%d wall_seconds=%.3f%n",
                    reason, complete, (double) graph.removedEdgeCount() / graph.initialEdgeCount(), t, accepted, seconds(start));
        }
        // All compressed streams and progress are closed before this marker can exist.
        if (reason.equals("P_STOP") || reason.equals("ALL_EDGES_REMOVED")) {
            Files.writeString(output.resolve(".complete"), "request interval completed\n", StandardOpenOption.CREATE_NEW);
        }
    }

    private static void writeRemoval(BufferedWriter out, long index, Removal r) throws IOException {
        int[] edges = r.edgeIds();
        out.write(index + "," + r.demandIndex() + "," + r.source() + "," + r.target() + "," + edges.length + ",");
        for (int i = 0; i < edges.length; i++) { if (i > 0) out.write(';'); out.write(Integer.toString(edges[i])); }
        out.newLine();
    }
    private static void writeState(BufferedWriter out, long t, long accepted, State s, int n, int e) throws IOException {
        out.write(t + "," + accepted + "," + s.edgeIndex() + "," + (double) s.edgeIndex() / e + ","
                + s.largestClusterSize() + "," + s.P(n) + ","
                + (s.meanClusterSizeDefined() ? Double.toString(s.meanClusterSize()) : "") + "," + s.meanClusterSizeDefined());
        out.newLine();
    }
    private static void progress(BufferedWriter out, String phase, long start, long t, long a,
                                 SquareLattice graph, Memory memory) throws IOException {
        memory.sample();
        out.write(phase + "," + seconds(start) + "," + t + "," + a + "," + graph.removedEdgeCount()
                + "," + (double) graph.removedEdgeCount() / graph.initialEdgeCount() + "," + cpuSeconds() + "," + memory.current + "\n");
        out.flush();
    }
    private static double seconds(long start) { return (System.nanoTime() - start) / 1e9; }
    private static double cpuSeconds() {
        return ProcessHandle.current().info().totalCpuDuration().map(d -> d.toNanos() / 1e9).orElse(Double.NaN);
    }
    private static final class Memory {
        long maximum, current;
        void sample() { current = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); maximum = Math.max(maximum, current); }
    }
    private static BufferedWriter writer(Path file) throws IOException {
        return Files.newBufferedWriter(file, StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
    }
    private static BufferedWriter gzip(Path file) throws IOException {
        return new BufferedWriter(new java.io.OutputStreamWriter(new GZIPOutputStream(
                Files.newOutputStream(file, StandardOpenOption.CREATE_NEW)), StandardCharsets.UTF_8));
    }
    private static String implementationHash() throws Exception {
        Path classes = Path.of(LatticeCurveRun.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (var files = Files.walk(classes)) {
            for (Path path : files.filter(p -> p.toString().endsWith(".class")).sorted().toList()) {
                digest.update(classes.relativize(path).toString().getBytes(StandardCharsets.UTF_8));
                digest.update(Files.readAllBytes(path));
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }
    private static void writeJson(Path file, Map<String, Object> values) throws IOException {
        try (BufferedWriter out = writer(file)) {
            out.write("{\n"); int i = 0;
            for (var entry : values.entrySet()) {
                if (i++ > 0) out.write(",\n");
                Object v = entry.getValue();
                out.write("  " + quote(entry.getKey()) + ": ");
                if (v == null || v instanceof Double d && !Double.isFinite(d)) out.write("null");
                else if (v instanceof Number || v instanceof Boolean) out.write(v.toString());
                else out.write(quote(v.toString()));
            }
            out.write("\n}\n");
        }
    }
    private static String quote(String text) {
        return "\"" + text.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n").replace("\r", "\\r") + "\"";
    }
}
