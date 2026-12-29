package spp;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Random;
import java.util.Set;

/** Uniform G(N,M) sampling with M = round(kbar N / 2), without connectivity conditioning. */
public final class ErGraphGenerator {
    private ErGraphGenerator() {}

    public static SimpleGraph generate(int vertexCount, double meanDegree, long seed) {
        if (vertexCount < 1 || vertexCount == Integer.MAX_VALUE) {
            throw new IllegalArgumentException("vertexCount must be positive and allow offset storage");
        }
        if (!Double.isFinite(meanDegree) || meanDegree < 0.0
                || meanDegree > vertexCount - 1.0) {
            throw new IllegalArgumentException("meanDegree must be finite and in [0, N-1]");
        }
        long possibleEdges = (long) vertexCount * (vertexCount - 1L) / 2L;
        long edgeCount = Math.round(meanDegree * (vertexCount / 2.0));
        if (edgeCount > possibleEdges || 2L * edgeCount > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("requested edge count exceeds graph storage capacity");
        }

        // Floyd's algorithm draws a uniform subset without enumerating the complete graph.
        Random random = new Random(seed);
        Set<Long> selected = new HashSet<>();
        for (long index = possibleEdges - edgeCount; index < possibleEdges; index++) {
            long candidate = random.nextLong(index + 1L);
            if (!selected.add(candidate)) {
                selected.add(index);
            }
        }
        long[] indices = new long[(int) edgeCount];
        int next = 0;
        for (long index : selected) {
            indices[next++] = index;
        }
        Arrays.sort(indices);
        int[][] endpoints = new int[indices.length][2];
        for (int edge = 0; edge < indices.length; edge++) {
            int source = sourceForIndex(vertexCount, indices[edge]);
            long rowStart = rowStart(vertexCount, source);
            endpoints[edge][0] = source;
            endpoints[edge][1] = source + 1 + (int) (indices[edge] - rowStart);
        }
        return new SimpleGraph(vertexCount, endpoints);
    }

    private static int sourceForIndex(int vertexCount, long edgeIndex) {
        int low = 0;
        int high = vertexCount - 2;
        while (low <= high) {
            int middle = low + (high - low) / 2;
            if (rowStart(vertexCount, middle) <= edgeIndex) {
                low = middle + 1;
            } else {
                high = middle - 1;
            }
        }
        return high;
    }

    private static long rowStart(int vertexCount, int source) {
        return (long) source * (2L * vertexCount - source - 1L) / 2L;
    }
}
