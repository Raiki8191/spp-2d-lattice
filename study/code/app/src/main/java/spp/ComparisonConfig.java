package spp;

import java.io.PrintStream;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

/** Configuration exclusively for the optional ER/lattice fragmentation experiment. */
public record ComparisonConfig(
        String graph, int N, int L, double kbar, int C, long seed, int runs,
        long maxSteps, String stop, double pStop, double PStop,
        int interval, boolean snapshots, Path output, boolean dryRun) {
    public ComparisonConfig {
        if (!Set.of("er", "lattice").contains(graph)) fail("graph must be er or lattice");
        if (N < 2) fail("N must be at least 2");
        if (graph.equals("lattice") && (L < 3 || (long) L * L != N
                || 4L * N > Integer.MAX_VALUE)) fail("invalid lattice L/N or storage capacity");
        if (graph.equals("er") && (N == Integer.MAX_VALUE || !Double.isFinite(kbar) || kbar < 0 || kbar > N - 1.0)) fail("invalid ER N/kbar");
        long edges = graph.equals("er") ? Math.round(kbar * N / 2.0) : 2L * L * L;
        if (edges > Integer.MAX_VALUE / 2) fail("adjacency storage exceeds int capacity");
        if (C < 1 || runs < 1 || maxSteps < 0 || interval < 1) fail("invalid C/runs/max-steps/interval");
        if (!Set.of("all-edges", "removed-fraction", "largest-fraction").contains(stop)) fail("invalid stop");
        if (!Double.isFinite(pStop) || pStop <= 0 || pStop > 1) fail("p-stop must be in (0,1]");
        if (!Double.isFinite(PStop) || PStop <= 0 || PStop > 1) fail("P-stop must be in (0,1]");
        if (output == null) fail("output is required");
    }

    public int initialEdges() {
        return graph.equals("er") ? (int) Math.round(kbar * N / 2.0) : 2 * L * L;
    }

    public static ComparisonConfig parse(String[] args) {
        Set<String> flags = Set.of("graph", "N", "L", "kbar", "C", "seed", "runs",
                "max-steps", "stop", "p-stop", "P-stop", "interval", "snapshots", "output", "dry-run");
        Map<String, String> values = new HashMap<>();
        for (int i = 0; i < args.length; i++) {
            if (!args[i].startsWith("--")) throw new IllegalArgumentException("expected --option: " + args[i]);
            String key = args[i].substring(2);
            if (!flags.contains(key) || values.containsKey(key)) throw new IllegalArgumentException("unknown/duplicate option: " + key);
            if (key.equals("dry-run")) values.put(key, "true");
            else {
                if (++i == args.length || args[i].startsWith("--")) throw new IllegalArgumentException("missing value for " + key);
                values.put(key, args[i]);
            }
        }
        String graph = values.getOrDefault("graph", "lattice");
        if (graph.equals("er") && values.containsKey("L")) fail("ER uses --N, not --L");
        if (graph.equals("lattice") && values.containsKey("kbar")) fail("lattice degree is determined by L");
        int L = Integer.parseInt(values.getOrDefault("L", values.containsKey("N") ? "0" : "4"));
        int n = Integer.parseInt(values.getOrDefault("N", graph.equals("er") ? "16" : Long.toString((long) L * L)));
        if (graph.equals("lattice") && !values.containsKey("L") && values.containsKey("N")) L = (int) Math.sqrt(n);
        String budget = values.getOrDefault("C", "unbounded");
        int c = budget.equalsIgnoreCase("unbounded") || budget.equals("N") ? n : Integer.parseInt(budget);
        if (!values.containsKey("output")) fail("--output must name a new directory (also for dry-run)");
        String stop = values.getOrDefault("stop", "all-edges");
        if (stop.equals("largest-fraction") && !values.containsKey("P-stop")) fail("largest-fraction requires --P-stop");
        if (values.containsKey("p-stop") && !stop.equals("removed-fraction")) fail("p-stop requires removed-fraction");
        if (values.containsKey("P-stop") && !stop.equals("largest-fraction")) fail("P-stop requires largest-fraction");
        String snapshots = values.getOrDefault("snapshots", "true");
        if (!snapshots.equals("true") && !snapshots.equals("false")) fail("snapshots must be true or false");
        return new ComparisonConfig(graph, n, graph.equals("lattice") ? L : 0,
                Double.parseDouble(values.getOrDefault("kbar", "4")), c,
                Long.parseLong(values.getOrDefault("seed", "42")), Integer.parseInt(values.getOrDefault("runs", "1")),
                Long.parseLong(values.getOrDefault("max-steps", "1000000")), stop,
                Double.parseDouble(values.getOrDefault("p-stop", "1")),
                Double.parseDouble(values.getOrDefault("P-stop", "1")),
                Integer.parseInt(values.getOrDefault("interval", "1")), Boolean.parseBoolean(snapshots),
                Path.of(values.get("output")), values.containsKey("dry-run"));
    }

    public void describe(PrintStream out) {
        out.printf("boundary=%s graph=%s N=%d L=%d M=%d mean_degree=%.8f C=%d runs=%d base_seed=%d%n",
                graph.equals("lattice") ? "PBC" : "not_applicable", graph, N, L, initialEdges(), 2.0 * initialEdges() / N, C, runs, seed);
        out.printf("stop=%s p_stop=%s P_stop=%s max_steps=%d interval=%d snapshots=%s output=%s dry_run=%s%n",
                stop, pStop, PStop, maxSteps, interval, snapshots, output.toAbsolutePath(), dryRun);
    }

    public static void help(PrintStream out) {
        out.println("ER/lattice comparison: --compare --graph er|lattice --N <vertices> | --L <side>");
        out.println("  --kbar <mean degree, ER only, default 4> --C <integer|N|unbounded, default unbounded>");
        out.println("  --seed <long, default 42> --runs <integer, default 1> --output <NEW directory>");
        out.println("  --max-steps <requests, default 1000000> --interval <output stride, default 1>");
        out.println("  --stop all-edges|removed-fraction|largest-fraction (default all-edges)");
        out.println("  --p-stop <fraction> for removed-fraction; --P-stop <fraction> for largest-fraction");
        out.println("  --snapshots true|false (default true) --dry-run --help");
        out.println("All modes retain the request cap. Maxima apply only to observed deletions unless all edges are removed.");
    }

    private static void fail(String message) { throw new IllegalArgumentException(message); }
}
