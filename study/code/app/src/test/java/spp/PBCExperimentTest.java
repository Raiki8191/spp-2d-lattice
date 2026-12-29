package spp;

import static org.junit.jupiter.api.Assertions.*;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PBCExperimentTest {
    // The adapter intentionally restricts output to this repository's explicit PBC root.
    private Path output() {
        Path cwd = Path.of("").toAbsolutePath();
        Path root = Files.isRegularFile(cwd.resolve("AGENTS.md")) ? cwd : cwd.getParent();
        return root.resolve("app/out/pbc/adapter-test-" + UUID.randomUUID());
    }
    private String[] args(Path output, String seed) {
        return new String[]{"--L","3","--C","1","--runs","2","--seed",seed,
                "--experiment-id","adapter-test","--output",output.toString()};
    }
    @Test void validatesCompletedRunsBeforeResumeAndRejectsChangedSeedOrBytes() throws Exception {
        Path output = output();
        PBCExperiment.main(args(output,"42"));
        Path result = output.resolve("L=3/C=1/runs/run=0000/L=3/C=1/results.csv");
        byte[] original = Files.readAllBytes(result);
        PBCExperiment.main(args(output,"42"));
        assertArrayEquals(original, Files.readAllBytes(result));
        assertThrows(Exception.class, () -> PBCExperiment.main(args(output,"43")));
        Files.writeString(result,"corrupted\n");
        assertThrows(Exception.class, () -> PBCExperiment.main(args(output,"42")));
    }
    @Test void preservesInterruptedAttemptAndRestartsOnlyUnfinishedRun() throws Exception {
        Path output = output();
        Path partial = output.resolve("L=3/C=1/runs/run=0000");
        // Remove only a synthetic completion marker to emulate an interrupted test attempt.
        String[] args = args(output,"42");
        PBCExperiment.main(args);
        Path marker = partial.resolve(".complete");
        Files.delete(marker); // Only synthetic test data, never production data.
        Files.writeString(partial.resolve("interrupted.txt"),"keep me");
        PBCExperiment.main(args);
        try (var archives = Files.list(output.resolve("L=3/C=1/incomplete"))) {
            Path archived = archives.findFirst().orElseThrow();
            assertEquals("keep me",Files.readString(archived.resolve("interrupted.txt")));
        }
        assertTrue(Files.isRegularFile(marker));
    }
    @Test void dryRunDoesNotCreateOutputAndUnknownOutputIsRefused() throws Exception {
        Path output = output();
        String[] normal = args(output,"42");
        String[] dry = java.util.Arrays.copyOf(normal,normal.length+1);
        dry[dry.length-1]="--dry-run";
        PBCExperiment.main(dry);
        assertFalse(Files.exists(output));
        Files.createDirectories(output.resolve("L=3/C=1/runs"));
        assertThrows(Exception.class, () -> PBCExperiment.main(normal));
    }
}
