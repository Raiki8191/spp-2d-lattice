package spp;

import java.io.IOException;
import java.io.PrintStream;
import java.nio.file.Path;

/** Application entry point for a small, deterministic SPP parameter sweep. */
public final class ShortestPathPercolation {
    private ShortestPathPercolation() {}

    public static void main(String[] args) throws IOException {
        if (args.length > 0 && "--compare".equals(args[0])) {
            ComparisonExperiment.execute(java.util.Arrays.copyOfRange(args, 1, args.length), System.out);
            return;
        }
        if (args.length == 1 && "--help".equals(args[0])) {
            ComparisonConfig.help(System.out);
            return;
        }
        if (args.length == 1 && "--pilot".equals(args[0])) {
            SPPPilot.runDefault(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-benchmark".equals(args[0])) {
            SPPScalingBenchmark.runDefault(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-benchmark-large".equals(args[0])) {
            SPPScalingBenchmark.runLargeDefault(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-v1".equals(args[0])) {
            SPPScalingV1.runDefault(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-v1-smoke".equals(args[0])) {
            SPPScalingV1.runSmoke(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-v1-order-check".equals(args[0])) {
            SPPScalingV1.runOrderCheckDefault(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-v2-benchmark".equals(args[0])) {
            SPPScalingV2Benchmark.runDefault(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-v2-benchmark-smoke".equals(args[0])) {
            SPPScalingV2Benchmark.runSmoke(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-v2-main".equals(args[0])) {
            SPPScalingV2.runMain(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-v2-stop-audit".equals(args[0])) {
            SPPScalingV2.runStopAudit(System.out);
            return;
        }
        if (args.length == 1 && "--scaling-v2-main-smoke".equals(args[0])) {
            SPPScalingV2.runSmoke(System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l192-benchmark".equals(args[0])) {
            SPPUnboundedL192.run(SPPUnboundedL192.benchmarkStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l192-pilot".equals(args[0])) {
            SPPUnboundedL192.run(SPPUnboundedL192.pilotStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l192-main".equals(args[0])) {
            SPPUnboundedL192.run(SPPUnboundedL192.mainStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l192-stop-audit".equals(args[0])) {
            SPPUnboundedL192.run(SPPUnboundedL192.auditStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l256-benchmark".equals(args[0])) {
            SPPUnboundedL256.run(SPPUnboundedL256.benchmarkStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l256-pilot".equals(args[0])) {
            SPPUnboundedL256.run(SPPUnboundedL256.pilotStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l256-stop-audit".equals(args[0])) {
            SPPUnboundedL256.run(SPPUnboundedL256.auditStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l320-benchmark".equals(args[0])) {
            SPPUnboundedL320.run(SPPUnboundedL320.benchmarkStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l320-pilot".equals(args[0])) {
            SPPUnboundedL320.run(SPPUnboundedL320.pilotStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l320-stop-audit".equals(args[0])) {
            SPPUnboundedL320.run(SPPUnboundedL320.auditStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l384-benchmark".equals(args[0])) {
            SPPUnboundedL384.run(SPPUnboundedL384.benchmarkStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l384-pilot".equals(args[0])) {
            SPPUnboundedL384.run(SPPUnboundedL384.pilotStage(), System.out);
            return;
        }
        if (args.length == 1 && "--unbounded-l384-stop-audit".equals(args[0])) {
            SPPUnboundedL384.run(SPPUnboundedL384.auditStage(), System.out);
            return;
        }
        if (args.length != 0) {
            throw new IllegalArgumentException(
                    "supported arguments: --pilot, --scaling-benchmark, "
                            + "--scaling-benchmark-large, --scaling-v1, "
                            + "--scaling-v1-smoke, --scaling-v1-order-check, "
                            + "--scaling-v2-benchmark, --scaling-v2-benchmark-smoke, "
                            + "--scaling-v2-main, --scaling-v2-stop-audit, "
                            + "--scaling-v2-main-smoke, --unbounded-l192-benchmark, "
                            + "--unbounded-l192-pilot, --unbounded-l192-main, "
                            + "--unbounded-l192-stop-audit, --unbounded-l256-benchmark, "
                            + "--unbounded-l256-pilot, --unbounded-l256-stop-audit, "
                            + "--unbounded-l320-benchmark, --unbounded-l320-pilot, "
                            + "--unbounded-l320-stop-audit, --unbounded-l384-benchmark, "
                            + "--unbounded-l384-pilot, --unbounded-l384-stop-audit");
        }
        new SPPParameterSweepRunner(createSmokeSweepPlan()).run(System.out);
    }

    public static SPPSweepPlan createSmokeSweepPlan() {
        return new SPPSweepPlan(
                new int[] {4, 6},
                new int[] {1, 2},
                true,
                2,
                20,
                5,
                MeasurementMode.ACCEPTED_REQUEST,
                BoundaryCondition.PERIODIC,
                42L,
                Path.of("out", "pbc", "sweep-smoke"));
    }

    public static SPPConfig createDefaultConfig() {
        return new SPPConfig(
                4,
                2,
                2,
                20,
                5,
                BoundaryCondition.PERIODIC,
                42L,
                Path.of("out", "pbc", "spp"));
    }

    /** Runs one configured batch and prints a concise completion summary. */
    public static Path run(SPPConfig config, PrintStream output) throws IOException {
        if (config == null) {
            throw new IllegalArgumentException("config must not be null");
        }
        if (output == null) {
            throw new IllegalArgumentException("output must not be null");
        }

        Path outputPath = new SPPExperimentRunner(config).run();
        output.println("L=" + config.L());
        output.println("C=" + config.C());
        output.println("runs=" + config.runs());
        output.println("output=" + outputPath.toAbsolutePath());
        output.println("SPP experiment completed successfully.");
        return outputPath;
    }
}
