package spp;

import java.io.IOException;
import java.io.InputStream;
import java.io.PrintStream;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;

/** PBC-only adapter around the existing request-level simulator, with verified run checkpoints. */
public final class PBCExperiment {
    private PBCExperiment() {}

    public static void main(String[] args) throws Exception {
        Map<String, String> options = new HashMap<>();
        for (int i = 0; i < args.length; i++) {
            String key = args[i];
            if (!java.util.Set.of("--L", "--C", "--runs", "--seed", "--output",
                    "--experiment-id", "--max-steps", "--threshold", "--dry-run").contains(key)
                    || options.containsKey(key)) throw new IllegalArgumentException("Unknown/duplicate option: " + key);
            if (key.equals("--dry-run")) options.put(key, "true");
            else {
                if (++i >= args.length) throw new IllegalArgumentException("Missing value: " + key);
                options.put(key, args[i]);
            }
        }
        int l = Integer.parseInt(required(options, "--L"));
        int n = Math.multiplyExact(l, l);
        String budget = options.getOrDefault("--C", "N");
        int c = budget.equalsIgnoreCase("N") || budget.equalsIgnoreCase("unbounded")
                ? n : Integer.parseInt(budget);
        int runs = Integer.parseInt(options.getOrDefault("--runs", "20"));
        long seed = Long.parseLong(options.getOrDefault("--seed", "42"));
        long maxSteps = Long.parseLong(options.getOrDefault("--max-steps", Long.toString(SPPPilot.maxStepsForL(l))));
        double threshold = Double.parseDouble(options.getOrDefault("--threshold", "1"));
        String experimentId = required(options, "--experiment-id");
        if (!experimentId.matches("[a-zA-Z0-9][a-zA-Z0-9_-]{0,80}")) throw new IllegalArgumentException("Invalid experiment ID");
        Path repo = repository();
        Path allowed = repo.resolve("app/out/pbc").normalize();
        Path campaign = Path.of(required(options, "--output")).toAbsolutePath().normalize();
        requireInside(campaign, allowed);
        Path condition = campaign.resolve("L=" + l).resolve("C=" + c);
        SPPConfig check = config(l, c, maxSteps, threshold, seed, condition);
        if (runs < 1) throw new IllegalArgumentException("runs must be positive");
        String fingerprint = implementationHash();
        System.out.printf("boundary_condition=PBC L=%d N=%d E=%d C=%d runs=%d base_seed=%d max_steps=%d stop=P<=%.12g overwrite=false output=%s%n",
                l, n, 2L * n, c, runs, seed, maxSteps, threshold / l, condition);
        if (options.containsKey("--dry-run")) return;
        Files.createDirectories(condition);
        try (FileChannel channel = FileChannel.open(condition.resolve("run.lock"),
                StandardOpenOption.CREATE, StandardOpenOption.WRITE);
                FileLock lock = channel.tryLock()) {
            if (lock == null) throw new IOException("Another process owns this condition");
            Map<String, String> identity = new LinkedHashMap<>();
            identity.put("schema", "spp-pbc-v1");
            identity.put("boundary_condition", "PBC");
            identity.put("L", Integer.toString(l)); identity.put("lattice_size", Integer.toString(l));
            identity.put("node_count", Integer.toString(n)); identity.put("edge_count", Long.toString(2L * n));
            identity.put("C", Integer.toString(c)); identity.put("runs", Integer.toString(runs));
            identity.put("base_seed", Long.toString(seed)); identity.put("experiment_id", experimentId);
            identity.put("max_steps", Long.toString(maxSteps)); identity.put("measurement_mode", "ACCEPTED_REQUEST");
            identity.put("stop_mode", "TRANSITION_WINDOW_COMPLETE");
            identity.put("transition_threshold_multiplier", Double.toString(threshold));
            identity.put("implementation_sha256", fingerprint);
            Path identityPath = condition.resolve("config.properties");
            if (Files.exists(identityPath)) {
                Properties saved = readProperties(identityPath);
                if (!saved.equals(properties(identity))) throw new IOException("PBC configuration/code differs; use a new ExperimentId: " + condition);
                if (!Files.isRegularFile(condition.resolve("config.json"))) throw new IOException("Missing config.json: " + condition);
            } else {
                if (Files.exists(condition.resolve("config.json")) || Files.exists(condition.resolve("runs")))
                    throw new IOException("Unidentified prior output; use a new ExperimentId: " + condition);
                writeProperties(identityPath, identity);
                Map<String, Object> json = new LinkedHashMap<>();
                identity.forEach((key, value) -> {
                    if (java.util.Set.of("L", "lattice_size", "node_count", "edge_count", "C", "runs", "max_steps").contains(key))
                        json.put(key, Long.parseLong(value));
                    else if (key.equals("transition_threshold_multiplier")) json.put(key, Double.parseDouble(value));
                    else json.put(key, value);
                });
                json.put("created_at_utc", Instant.now().toString());
                writeJson(condition.resolve("config.json"), json);
            }
            for (int run = 0; run < runs; run++) {
                Path shard = condition.resolve("runs").resolve(String.format("run=%04d", run));
                long runBaseSeed = seed + run; // Preserve SeedUtils' documented wrapping arithmetic.
                SPPConfig runConfig = config(l, c, maxSteps, threshold, runBaseSeed, shard);
                Path marker = shard.resolve(".complete");
                if (Files.exists(marker)) {
                    verifyCompleted(runConfig, run, marker);
                    System.out.printf("SKIP L=%d C=%d run=%d verified%n", l, c, run);
                    continue;
                }
                if (Files.exists(shard)) {
                    Path archive = condition.resolve("incomplete").resolve(shard.getFileName() + "-" + UUID.randomUUID());
                    requireInside(shard.toAbsolutePath().normalize(), allowed);
                    requireInside(archive.toAbsolutePath().normalize(), allowed);
                    Files.createDirectories(archive.getParent());
                    Files.move(shard, archive);
                    System.out.println("PRESERVED incomplete attempt: " + archive);
                }
                System.out.printf("START L=%d C=%d run=%d run_seed=%d%n", l, c, run, SeedUtils.runSeed(runBaseSeed, 0));
                SPPExperimentRunner runner = new SPPExperimentRunner(runConfig);
                runner.run();
                validateRun(runConfig);
                Map<String, String> completed = new LinkedHashMap<>();
                completed.put("run_index", Integer.toString(run));
                completed.put("run_seed", Long.toString(SeedUtils.runSeed(runBaseSeed, 0)));
                completed.put("results_sha256", hash(runner.outputPath()));
                completed.put("summary_sha256", hash(runner.runSummaryPath()));
                completed.put("metadata_sha256", hash(runner.outputPath().getParent().resolve("metadata.json")));
                writeProperties(marker, completed);
                System.out.printf("DONE L=%d C=%d run=%d%n", l, c, run);
            }
        }
    }

    private static SPPConfig config(int l, int c, long maxSteps, double threshold, long seed, Path output) {
        return new SPPConfig(l, c, 1, maxSteps, 1, MeasurementMode.ACCEPTED_REQUEST,
                RunStopMode.TRANSITION_WINDOW_COMPLETE, threshold, false,
                BoundaryCondition.PERIODIC, seed, output);
    }

    private static void verifyCompleted(SPPConfig config, int run, Path marker) throws Exception {
        Properties p = readProperties(marker);
        Path result = SPPExperimentRunner.resultPath(config);
        if (!Integer.toString(run).equals(p.getProperty("run_index"))
                || !Long.toString(SeedUtils.runSeed(config.baseSeed(), 0)).equals(p.getProperty("run_seed"))
                || !hash(result).equals(p.getProperty("results_sha256"))
                || !hash(SPPExperimentRunner.runSummaryPath(config)).equals(p.getProperty("summary_sha256"))
                || !hash(result.getParent().resolve("metadata.json")).equals(p.getProperty("metadata_sha256")))
            throw new IOException("Completed PBC run identity/hash mismatch: " + marker);
        validateRun(config);
    }

    private static void validateRun(SPPConfig config) throws IOException {
        long n = (long) config.L() * config.L(), edges = 2 * n;
        long previousStep = -1, previousRemoved = -1, previousAccepted = -1;
        long lastStep = 0, lastRemoved = 0;
        double lastP = 1;
        int count = 0;
        try (var reader = Files.newBufferedReader(SPPExperimentRunner.resultPath(config), StandardCharsets.UTF_8)) {
            if (!CsvWriter.HEADER.equals(reader.readLine())) throw new IOException("Invalid result header");
            for (String line; (line = reader.readLine()) != null;) {
                String[] f = line.split(",", -1);
                if (f.length != 14) throw new IOException("Invalid result width");
                long step = Long.parseLong(f[3]), removed = Long.parseLong(f[4]), remaining = Long.parseLong(f[5]);
                long accepted = Long.parseLong(f[11]), rejected = Long.parseLong(f[12]);
                long largest = Long.parseLong(f[7]);
                double p = Double.parseDouble(f[6]), P = Double.parseDouble(f[8]), S = Double.parseDouble(f[10]);
                if (!f[0].equals("0") || Integer.parseInt(f[1]) != config.L() || Integer.parseInt(f[2]) != config.C()
                        || Long.parseLong(f[13]) != SeedUtils.runSeed(config.baseSeed(), 0)
                        || step <= previousStep || removed < previousRemoved || removed > edges || remaining < 0
                        || removed + remaining != edges || accepted + rejected != step || accepted < 0 || rejected < 0
                        || !Double.isFinite(p) || Math.abs(p - (double) removed / edges) > 1e-12
                        || largest < 1 || largest > n || !Double.isFinite(P) || P > lastP
                        || Math.abs(P - (double) largest / n) > 1e-12 || !Double.isFinite(S) || S < 0 || S > n
                        || (count == 0 && (step != 0 || removed != 0 || accepted != 0 || P != 1.0))
                        || (count > 0 && removed > previousRemoved && accepted - previousAccepted != 1))
                    throw new IOException("PBC output invariant failure at row " + (count + 1));
                previousStep = lastStep = step; previousRemoved = lastRemoved = removed;
                previousAccepted = accepted; lastP = P; count++;
            }
        }
        var lines = Files.readAllLines(SPPExperimentRunner.runSummaryPath(config), StandardCharsets.UTF_8);
        if (count < 2 || lines.size() != 2 || !RunSummaryWriter.HEADER.equals(lines.get(0))) throw new IOException("Missing PBC terminal summary");
        String[] s = lines.get(1).split(",", -1);
        if (s.length != 8 || Long.parseLong(s[1]) != SeedUtils.runSeed(config.baseSeed(), 0)
                || Long.parseLong(s[2]) != lastStep || Long.parseLong(s[3]) != lastRemoved
                || Math.abs(Double.parseDouble(s[4]) - (double) lastRemoved / edges) > 1e-12
                || Math.abs(Double.parseDouble(s[5]) - lastP) > 1e-12)
            throw new IOException("PBC summary does not match final measurement");
        if (!(s[6].equals("ALL_EDGES_REMOVED") && lastRemoved == edges)
                && !(s[6].equals("TRANSITION_WINDOW_COMPLETE") && lastP <= config.transitionThresholdMultiplier() / config.L()))
            throw new IOException("Requested transition window incomplete; attempt preserved, no completion marker. Reason=" + s[6]);
    }

    private static String required(Map<String, String> options, String key) {
        String value = options.get(key);
        if (value == null) throw new IllegalArgumentException("Required: " + key);
        return value;
    }

    private static void requireInside(Path path, Path root) throws IOException {
        if (!path.startsWith(root) || path.equals(root)) throw new IOException("Output must be below " + root);
        Path repository = repository();
        for (Path p = path; p != null && p.startsWith(repository); p = p.getParent())
            if (Files.isSymbolicLink(p)) throw new IOException("Symbolic link in output path: " + p);
    }

    private static Path repository() throws IOException {
        Path current = Path.of("").toAbsolutePath().normalize();
        if (Files.isRegularFile(current.resolve("AGENTS.md"))) return current;
        if (current.getFileName().toString().equals("app")
                && Files.isRegularFile(current.getParent().resolve("AGENTS.md"))) return current.getParent();
        throw new IOException("Run from this repository root or its app directory");
    }

    private static Properties properties(Map<String, String> values) {
        Properties p = new Properties(); p.putAll(values); return p;
    }
    private static Properties readProperties(Path path) throws IOException {
        Properties p = new Properties();
        try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) { p.load(reader); }
        return p;
    }
    private static void writeProperties(Path path, Map<String, String> values) throws IOException {
        StringBuilder text = new StringBuilder();
        values.forEach((key, value) -> text.append(key).append('=').append(value).append('\n'));
        Files.writeString(path, text, StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
    }
    private static void writeJson(Path path, Map<String, Object> values) throws IOException {
        StringBuilder text = new StringBuilder("{\n"); int i = 0;
        for (var e : values.entrySet()) {
            if (i++ > 0) text.append(",\n");
            text.append("  \"").append(e.getKey()).append("\": ");
            Object v = e.getValue();
            if (v instanceof Number) text.append(v);
            else text.append('"').append(v.toString().replace("\\", "\\\\").replace("\"", "\\\"")).append('"');
        }
        Files.writeString(path, text.append("\n}\n"), StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW);
    }
    private static String hash(Path path) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(path)) {
            byte[] block = new byte[65536];
            for (int bytes; (bytes = input.read(block)) >= 0;) md.update(block, 0, bytes);
        }
        return HexFormat.of().formatHex(md.digest());
    }
    private static String implementationHash() throws Exception {
        Path source = Path.of(PBCExperiment.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        if (Files.isRegularFile(source)) return hash(source);
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (var paths = Files.walk(source.resolve("spp"))) {
            for (Path p : paths.filter(Files::isRegularFile).filter(p -> p.toString().endsWith(".class")).sorted().toList()) {
                md.update(source.relativize(p).toString().replace('\\', '/').getBytes(StandardCharsets.UTF_8));
                md.update(Files.readAllBytes(p));
            }
        }
        return HexFormat.of().formatHex(md.digest());
    }
}
