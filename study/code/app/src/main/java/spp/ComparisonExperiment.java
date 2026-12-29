package spp;

import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HexFormat;
import java.util.List;
import java.util.Random;
import spp.FragmentationAnalysis.Analysis;
import spp.FragmentationAnalysis.Event;
import spp.FragmentationAnalysis.Removal;
import spp.FragmentationAnalysis.Snapshot;
import spp.FragmentationAnalysis.State;

/** Optional comparison pipeline. It never writes to any legacy experiment file. */
public final class ComparisonExperiment {
    private static final long GRAPH_STREAM = 0x47524150485F5354L;
    private static final String STATS = "P,S,S_defined,s1,s2,s3,s4,s5,s1_fraction,s2_fraction,s3_fraction,s4_fraction,s5_fraction,component_count";
    private ComparisonExperiment() {}

    public static void main(String[] args) throws IOException { execute(args, System.out); }

    public static Path execute(String[] args, PrintStream out) throws IOException {
        if (args.length == 1 && args[0].equals("--help")) {
            ComparisonConfig.help(out);
            return null;
        }
        return run(ComparisonConfig.parse(args), out);
    }

    public static Path run(ComparisonConfig config, PrintStream out) throws IOException {
        config.describe(out);
        if (Files.exists(config.output())) throw new IOException("output already exists: " + config.output());
        if (config.dryRun()) return config.output();
        Path parent = config.output().toAbsolutePath().getParent();
        if (parent != null) Files.createDirectories(parent);
        // Exclusive reservation: an existing, even empty, experiment directory is never reused.
        Files.createDirectory(config.output());
        try (Outputs files = new Outputs(config.output())) {
            files.meta(-1, "schema_version", "spp-comparison-v1");
            files.meta(-1, "implementation_sha256", implementationHash());
            files.meta(-1, "java_version", System.getProperty("java.version"));
            files.meta(-1, "base_seed", config.seed());
            files.meta(-1, "graph", config.graph());
            files.meta(-1, "graph_ensemble", config.graph().equals("er") ? "G(N,M); M=round(kbar*N/2); not conditioned on connectivity" : "periodic square lattice (square torus)");
            files.meta(-1, "N", config.N()); files.meta(-1, "L", config.L());
            files.meta(-1, "initial_edges", config.initialEdges());
            files.meta(-1, "requested_kbar", config.graph().equals("er") ? config.kbar() : "not_applicable");
            files.meta(-1, "mean_degree", 2.0 * config.initialEdges() / config.N());
            files.meta(-1, "C", config.C()); files.meta(-1, "runs", config.runs());
            files.meta(-1, "budget_mode", config.C() >= config.N() - 1 ? "UNBOUNDED" : "FINITE");
            files.meta(-1, "boundary", config.graph().equals("lattice") ? "PBC" : "not_applicable");
            files.meta(-1, "boundary_condition", config.graph().equals("lattice") ? "PBC" : "not_applicable");
            files.meta(-1, "stop", config.stop()); files.meta(-1, "p_stop", config.pStop());
            files.meta(-1, "P_stop", config.PStop()); files.meta(-1, "max_steps", config.maxSteps());
            files.meta(-1, "output_stride", config.interval()); files.meta(-1, "snapshots", config.snapshots());
            files.meta(-1, "trajectory_stride_units", "edge: removed edge count; demand: accepted request ordinal; initial and final always included");
            files.meta(-1, "edge_order", "SOURCE_TO_TARGET; artificial intermediate states, secondary analysis");
            files.meta(-1, "event_tie_break", "integer s1 loss; earliest deleted edge / earliest accepted demand");
            files.meta(-1, "demand_semantics", "whole path is primary; rejected demands have zero drop, omitted from changing-state rows");
            files.meta(-1, "event_position", "p_at_max=p_after; edge p_minus=p_before and p_plus=p_after; not conventional mean-S peak");
            files.meta(-1, "undefined_S", "blank S and S_defined=false when N-s1=0; exclude exactly one largest component otherwise");
            files.meta(-1, "indexing", "realization and edge IDs zero-based; edge_index=number removed; demands start at 1; trace edge_order starts at 0");
            files.meta(-1, "seed_derivation", "run=SeedUtils.runSeed(base,run); pair/path=existing SeedUtils; graph=mix64(run XOR 0x47524150485F5354)");
            files.meta(-1, "snapshot_component_id", "minimum vertex ID in component; IDs can change between states; x=column y=row");
            files.meta(-1, "simulation", "original explicit OD trials, no geometric skipping; all stop rules evaluated only between demands");
            for (int run = 0; run < config.runs(); run++) executeRun(config, run, files, out);
        }
        Files.writeString(config.output().resolve(".complete"), "spp-comparison-v1\n", StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
        out.println("Comparison completed: " + config.output().toAbsolutePath());
        return config.output();
    }

    private static void executeRun(ComparisonConfig c, int run, Outputs f, PrintStream out) throws IOException {
        long started = System.nanoTime();
        long seed = SeedUtils.runSeed(c.seed(), run);
        long graphSeed = SeedUtils.mix64(seed ^ GRAPH_STREAM);
        ActiveGraph graph = c.graph().equals("er") ? ErGraphGenerator.generate(c.N(), c.kbar(), graphSeed) : new SquareLattice(c.L());
        List<Removal> removals = new ArrayList<>();
        EdgeRemovalObserver trace = f.trace.observerForRun(run, seed);
        SPPSimulator simulator = new SPPSimulator(graph, c.C(), new Random(SeedUtils.pairSeed(seed)),
                new Random(SeedUtils.pathSeed(seed)), (step, source, target, path) -> {
                    removals.add(new Removal(step, source, target, path.edgeIds()));
                    trace.edgesRemoved(step, source, target, path);
                });
        ClusterAnalyzer online = c.stop().equals("largest-fraction") ? new ClusterAnalyzer() : null;
        boolean threshold = online != null && (double) online.analyze(graph).largestClusterSize() / c.N() <= c.PStop();
        while (simulator.getStep() < c.maxSteps() && graph.remainingEdgeCount() > 0 && !threshold) {
            SPPStepResult step = simulator.step();
            if (step.accepted()) {
                if (c.stop().equals("removed-fraction")) threshold = (double) graph.removedEdgeCount() / graph.initialEdgeCount() >= c.pStop();
                if (online != null) threshold = (double) online.analyze(graph).largestClusterSize() / c.N() <= c.PStop();
            }
            if (simulator.getStep() % 100000 == 0) out.printf("run=%d requests=%d accepted=%d removed=%d/%d elapsed_ms=%d%n",
                    run, simulator.getStep(), simulator.getAcceptedRequests(), graph.removedEdgeCount(), graph.initialEdgeCount(), elapsed(started));
        }
        long simulationMs = elapsed(started);
        String reason = graph.remainingEdgeCount() == 0 ? "ALL_EDGES_REMOVED" : threshold ?
                (c.stop().equals("removed-fraction") ? "REMOVED_FRACTION" : "LARGEST_FRACTION") : "MAX_STEPS";
        boolean complete = graph.remainingEdgeCount() == 0;
        Analysis analysis = FragmentationAnalysis.analyze(graph, removals);
        int[][] endpoints = FragmentationAnalysis.edges(graph);
        for (int edge = 0; edge < endpoints.length; edge++) row(f.topology, c.graph(), run, edge, endpoints[edge][0], endpoints[edge][1]);
        int k = 0;
        writeTrajectory(f, c, run, seed, "edge", 0, 0, analysis.state(0));
        writeTrajectory(f, c, run, seed, "demand", 0, 0, analysis.state(0));
        int accepted = 0;
        for (Removal removal : removals) {
            accepted++;
            int end = k + removal.edgeIds().length;
            for (int edge = k + 1; edge <= end; edge++) {
                if (edge % c.interval() == 0 || edge == graph.removedEdgeCount())
                    writeTrajectory(f, c, run, seed, "edge", edge, removal.demandIndex(), analysis.state(edge));
            }
            if (accepted % c.interval() == 0 || end == graph.removedEdgeCount())
                writeTrajectory(f, c, run, seed, "demand", end, removal.demandIndex(), analysis.state(end));
            k = end;
        }
        for (Event event : new Event[] {analysis.demandEvent(), analysis.edgeEvent()}) {
            if (event == null) continue;
            State before = analysis.state(event.beforeEdgeIndex());
            State after = analysis.state(event.afterEdgeIndex());
            row(f.events, c.graph(), run, seed, event.eventType(),
                    (double) (before.largestClusterSize() - after.largestClusterSize()) / c.N(),
                    p(event.beforeEdgeIndex(), c), p(event.afterEdgeIndex(), c),
                    before.P(c.N()), after.P(c.N()), event.demandIndex(), event.beforeEdgeIndex(), event.afterEdgeIndex(),
                    event.pathLength(), before.largestClusterSize(), after.largestClusterSize(), complete);
            for (boolean isAfter : new boolean[] {false, true}) {
                int edgeIndex = isAfter ? event.afterEdgeIndex() : event.beforeEdgeIndex();
                State state = analysis.state(edgeIndex);
                List<Object> component = new ArrayList<>(List.of(c.graph(), run, seed, event.eventType(), isAfter ? "after" : "before",
                        event.demandIndex(), edgeIndex, p(edgeIndex, c)));
                appendStats(component, state, c.N()); row(f.components, component.toArray());
                if (c.snapshots()) {
                    Snapshot snapshot = FragmentationAnalysis.snapshot(graph, analysis, edgeIndex);
                    int[] ids = snapshot.componentIds(), sizes = snapshot.componentSizes();
                    for (int vertex = 0; vertex < c.N(); vertex++) row(f.snapshots, c.graph(), run, seed,
                            event.eventType(), isAfter ? "after" : "before", event.demandIndex(), edgeIndex, p(edgeIndex, c),
                            vertex, ids[vertex], sizes[vertex], c.graph().equals("lattice") ? vertex / c.L() : "",
                            c.graph().equals("lattice") ? vertex % c.L() : "");
                }
            }
            int[] path = event.pathEdgeIds();
            int selectedEventEdge = event.eventType().equals("EDGE") ? removedEdgeAt(analysis, event.afterEdgeIndex()) : -1;
            int vertex = event.source();
            for (int i = 0; i < path.length; i++) {
                int edge = path[i], next = endpoints[edge][0] == vertex ? endpoints[edge][1] : endpoints[edge][0];
                row(f.paths, c.graph(), run, event.eventType(), event.demandIndex(), i, edge, vertex, next,
                        event.eventType().equals("EDGE") ? edge == selectedEventEdge : true);
                vertex = next;
            }
        }
        writeRankMaxima(f, c, run, seed, analysis);
        Event demand = analysis.demandEvent(), edge = analysis.edgeEvent();
        row(f.summary, c.graph(), run, seed, graphSeed, SeedUtils.pairSeed(seed), SeedUtils.pathSeed(seed), c.N(), graph.initialEdgeCount(),
                2.0 * graph.initialEdgeCount() / c.N(), analysis.state(0).P(c.N()),
                drop(analysis, demand, c.N()), drop(analysis, edge, c.N()),
                demand == null ? "" : p(demand.afterEdgeIndex(), c), edge == null ? "" : p(edge.afterEdgeIndex(), c),
                simulator.getStep(), simulator.getAcceptedRequests(), simulator.getRejectedRequests(), graph.removedEdgeCount(),
                p(graph.removedEdgeCount(), c), analysis.state(graph.removedEdgeCount()).P(c.N()), reason, complete,
                demand != null, edge != null, simulationMs, elapsed(started));
        f.meta(run, "run_seed", seed); f.meta(run, "graph_seed", graphSeed);
        f.meta(run, "pair_seed", SeedUtils.pairSeed(seed)); f.meta(run, "path_seed", SeedUtils.pathSeed(seed));
        f.meta(run, "P0", analysis.state(0).P(c.N())); f.meta(run, "termination_reason", reason);
        f.meta(run, "observed_final_demand", simulator.getStep()); f.meta(run, "observed_final_edge_index", graph.removedEdgeCount());
        f.meta(run, "observed_p_min", 0); f.meta(run, "observed_p_max", p(graph.removedEdgeCount(), c));
        f.meta(run, "full_deletion_observed", complete);
        f.trace.finishRun(run);
        out.printf("run=%d reason=%s requests=%d removed=%d/%d simulation_ms=%d total_ms=%d%n",
                run, reason, simulator.getStep(), graph.removedEdgeCount(), graph.initialEdgeCount(), simulationMs, elapsed(started));
    }

    private static int removedEdgeAt(Analysis a, int afterIndex) {
        int offset = 0;
        for (Removal r : a.removals()) {
            int[] edges = r.edgeIds();
            if (afterIndex <= offset + edges.length) return edges[afterIndex - offset - 1];
            offset += edges.length;
        }
        throw new IllegalArgumentException("missing removed edge");
    }

    private static void writeRankMaxima(Outputs f, ComparisonConfig c, int run, long seed, Analysis a) throws IOException {
        for (String level : new String[] {"demand", "edge"}) {
            int[] best = new int[5], bestK = new int[5];
            long[] bestT = new long[5];
            List<Integer> indices = new ArrayList<>(); List<Long> times = new ArrayList<>();
            indices.add(0); times.add(0L);
            int k = 0;
            for (Removal r : a.removals()) {
                int end = k + r.edgeIds().length;
                if (level.equals("edge")) for (int i = k + 1; i <= end; i++) { indices.add(i); times.add(r.demandIndex()); }
                else { indices.add(end); times.add(r.demandIndex()); }
                k = end;
            }
            for (int j = 0; j < indices.size(); j++) {
                int[] sizes = a.state(indices.get(j)).sizes();
                for (int rank = 1; rank < 5; rank++) if (sizes[rank] > best[rank]) {
                    best[rank] = sizes[rank]; bestK[rank] = indices.get(j); bestT[rank] = times.get(j);
                }
            }
            for (int rank = 1; rank < 5; rank++) row(f.maxima, c.graph(), run, seed, level, rank + 1, best[rank],
                    (double) best[rank] / c.N(), p(bestK[rank], c), bestK[rank], bestT[rank]);
        }
    }

    private static double drop(Analysis a, Event e, int n) {
        return e == null ? 0 : (double) (a.state(e.beforeEdgeIndex()).largestClusterSize() - a.state(e.afterEdgeIndex()).largestClusterSize()) / n;
    }
    private static double p(int k, ComparisonConfig c) { return c.initialEdges() == 0 ? 0 : (double) k / c.initialEdges(); }
    private static long elapsed(long start) { return (System.nanoTime() - start) / 1000000; }
    private static void writeTrajectory(Outputs f, ComparisonConfig c, int run, long seed, String type, int k, long t, State state) throws IOException {
        List<Object> fields = new ArrayList<>(List.of(c.graph(), run, seed, type, k, t, p(k, c)));
        appendStats(fields, state, c.N()); row(f.trajectory, fields.toArray());
    }
    private static void appendStats(List<Object> fields, State state, int n) {
        fields.add(state.P(n)); fields.add(Double.isNaN(state.meanClusterSize()) ? "" : state.meanClusterSize());
        fields.add(!Double.isNaN(state.meanClusterSize()));
        int[] sizes = state.sizes();
        for (int value : sizes) fields.add(value);
        for (int value : sizes) fields.add((double) value / n);
        fields.add(state.componentCount());
    }

    private static String implementationHash() throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            for (Class<?> type : new Class<?>[] {ActiveGraph.class, BoundaryCondition.class, SquareLattice.class, SimpleGraph.class, ErGraphGenerator.class,
                    ShortestPathFinder.class, SPPSimulator.class, SeedUtils.class, ClusterAnalyzer.class, ClusterStats.class,
                    ShortestPathResult.class, SPPStepResult.class, EdgeRemovalTraceWriter.class, EdgeRemovalObserver.class,
                    FragmentationAnalysis.class, ComparisonConfig.class, ComparisonExperiment.class}) {
                digest.update(type.getName().getBytes(StandardCharsets.UTF_8));
                try (InputStream input = type.getResourceAsStream(type.getSimpleName() + ".class")) {
                    if (input == null) throw new IOException("missing implementation class: " + type);
                    digest.update(input.readAllBytes());
                }
                // Nested analysis classes implement the reconstruction itself.
                Class<?>[] nestedTypes = type.getDeclaredClasses();
                Arrays.sort(nestedTypes, Comparator.comparing(Class::getName));
                for (Class<?> nested : nestedTypes) try (InputStream input = nested.getResourceAsStream("/" + nested.getName().replace('.', '/') + ".class")) {
                    if (input == null) throw new IOException("missing nested implementation class: " + nested);
                    digest.update(input.readAllBytes());
                }
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException error) { throw new IllegalStateException(error); }
    }

    private static void row(BufferedWriter writer, Object... values) throws IOException {
        for (int i = 0; i < values.length; i++) {
            if (i > 0) writer.write(',');
            String value = String.valueOf(values[i]);
            if (value.contains(",") || value.contains("\"") || value.contains("\n") || value.contains("\r"))
                writer.write("\"" + value.replace("\"", "\"\"") + "\"");
            else writer.write(value);
        }
        writer.newLine();
    }

    private static final class Outputs implements AutoCloseable {
        private final List<BufferedWriter> writers = new ArrayList<>();
        final BufferedWriter trajectory, events, components, snapshots, paths, topology, summary, metadata, maxima;
        final EdgeRemovalTraceWriter trace;
        Outputs(Path path) throws IOException {
            try {
            trajectory = open(path, "trajectory.csv", "graph_type,realization_id,seed,state_type,edge_index,demand_index,p," + STATS);
            events = open(path, "events.csv", "graph_type,realization_id,seed,event_type,delta_P,p_before,p_after,P_before,P_after,demand_index,edge_index_before,edge_index,path_length,largest_cluster_before,largest_cluster_after,full_deletion_observed");
            components = open(path, "event_components.csv", "graph_type,realization_id,seed,event_type,phase,demand_index,edge_index,p," + STATS);
            snapshots = open(path, "snapshots.csv", "graph_type,realization_id,seed,event_type,phase,demand_index,edge_index,p,vertex_id,component_id,component_size,row,column");
            paths = open(path, "event_paths.csv", "graph_type,realization_id,event_type,demand_index,edge_index_in_request,edge_id,from_vertex,to_vertex,is_event_edge");
            topology = open(path, "topology.csv", "graph_type,realization_id,edge_id,source,target");
            summary = open(path, "summary.csv", "graph_type,realization_id,seed,graph_seed,pair_seed,path_seed,N,initial_edges,mean_degree,P0,max_delta_P_demand,max_delta_P_edge,p_at_max_demand_drop,p_at_max_edge_drop,final_demand,accepted_requests,rejected_requests,final_edge_index,final_p,final_P,termination_reason,full_deletion_observed,demand_event_available,edge_event_available,simulation_ms,total_ms");
            maxima = open(path, "rank_maxima.csv", "graph_type,realization_id,seed,state_type,rank,max_size,max_fraction,p,edge_index,demand_index");
            metadata = open(path, "metadata.csv", "realization_id,key,value");
            trace = EdgeRemovalTraceWriter.create(path.resolve("edge_removals.csv"));
            } catch (IOException | RuntimeException error) {
                for (BufferedWriter writer : writers) try { writer.close(); }
                catch (IOException closeError) { error.addSuppressed(closeError); }
                throw error;
            }
        }
        BufferedWriter open(Path path, String name, String header) throws IOException {
            BufferedWriter writer = Files.newBufferedWriter(path.resolve(name), StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
            writers.add(writer); writer.write(header); writer.newLine(); return writer;
        }
        void meta(int run, String key, Object value) throws IOException { row(metadata, run, key, value); }
        public void close() throws IOException {
            IOException failure = null;
            for (BufferedWriter writer : writers) try { writer.close(); } catch (IOException e) { failure = e; }
            try { trace.close(); } catch (IOException e) { failure = e; }
            if (failure != null) throw failure;
        }
    }
}
