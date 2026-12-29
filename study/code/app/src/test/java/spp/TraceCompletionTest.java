package spp;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class TraceCompletionTest {
    @TempDir Path temporaryDirectory;

    @Test
    void finishedRunRejectsOldAndNewObserversWhileOtherRunsRemainUsable() throws IOException {
        Path output = temporaryDirectory.resolve("trace.csv");
        ShortestPathResult path = new ShortestPathResult(1, new int[] {0});
        try (EdgeRemovalTraceWriter writer = EdgeRemovalTraceWriter.create(output)) {
            EdgeRemovalObserver first = writer.observerForRun(0, 11L);
            first.edgesRemoved(1L, 0, 1, path);
            writer.finishRun(0);
            writer.finishRun(0);
            assertThrows(IllegalStateException.class, () -> first.edgesRemoved(2L, 0, 1, path));
            assertThrows(IllegalStateException.class, () -> writer.observerForRun(0, 11L));
            EdgeRemovalObserver second = writer.observerForRun(1, 22L);
            second.edgesRemoved(3L, 0, 1, path);
            writer.finishRun(1);
            assertThrows(IllegalArgumentException.class, () -> writer.finishRun(-1));
        }
        List<String> lines = Files.readAllLines(output);
        assertEquals(3, lines.size());
        assertEquals("0,0,1,0,1,0,0,1,11", lines.get(1));
        assertEquals("1,0,3,0,1,0,0,1,22", lines.get(2));
    }

    @Test
    void activeRunsStillRejectDuplicateEdges() throws IOException {
        try (EdgeRemovalTraceWriter writer = EdgeRemovalTraceWriter.create(
                temporaryDirectory.resolve("duplicates.csv"))) {
            EdgeRemovalObserver observer = writer.observerForRun(0, 1L);
            ShortestPathResult path = new ShortestPathResult(1, new int[] {0});
            observer.edgesRemoved(1L, 0, 1, path);
            assertThrows(IllegalStateException.class, () -> observer.edgesRemoved(2L, 0, 1, path));
        }
    }
}
