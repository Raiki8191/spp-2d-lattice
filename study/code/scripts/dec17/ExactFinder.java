package spp;

import java.math.BigInteger;
import java.util.Arrays;
import java.util.Optional;
import java.util.random.RandomGenerator;

/**
 * Finds a uniformly selected shortest path on the currently active lattice edges.
 *
 * <p>This class reuses its BFS work arrays and is not thread-safe. The lattice edge state is read
 * during a search but is never modified.
 */
public final class ExactFinder {
    private static final BigInteger ONE = BigInteger.ONE;

    private final ActiveGraph lattice;
    private final int[] distances;
    private final BigInteger[] pathCounts;
    private final int[] queue;
    private final int[] reverse,back;
    private final long[] small;
    private int used;
    private int touchedCount;
    private byte[] randomBytes = new byte[0];

    public ExactFinder(ActiveGraph lattice) {
        if (lattice == null) {
            throw new IllegalArgumentException("lattice must not be null");
        }
        this.lattice = lattice;
        int vertexCount = lattice.vertexCount();
        this.distances = new int[vertexCount];
        Arrays.fill(distances, -1);
        this.pathCounts = new BigInteger[vertexCount];
        this.queue = new int[vertexCount];
        reverse=new int[vertexCount]; Arrays.fill(reverse,-1); back=new int[vertexCount]; small=new long[vertexCount];
    }

    /**
     * Searches active edges up to {@code budget} and returns one uniformly selected shortest path.
     */
    public Optional<ShortestPathResult> find(
            int source, int target, int budget, RandomGenerator randomGenerator) {
        validateInputs(source, target, budget, randomGenerator);
        clearPreviousSearch();

        int targetDistance = runBfs(source, target, budget);
        if (targetDistance < 0) {
            return Optional.empty();
        }

        int[] edgeIds = selectPath(source, target, targetDistance, randomGenerator);
        return Optional.of(new ShortestPathResult(targetDistance, edgeIds));
    }


    BigInteger count(int v){return small[v]==0?pathCounts[v]:BigInteger.valueOf(small[v]);}
    void copy(int w,int v){small[w]=small[v];pathCounts[w]=pathCounts[v];}
    void add(int w,int v){
        if(small[w]>0 && small[v]>0 && small[w]<=Long.MAX_VALUE-small[v]) small[w]+=small[v];
        else {pathCounts[w]=count(w).add(count(v)); small[w]=0;}
    }
    // Grow one whole layer at a time. The first contact layer is a cut of every geodesic.
    private int runBfs(int source,int target,int budget){
        int left=0,right=0,head=0,bh=0;
        queue[touchedCount++]=source; distances[source]=0; small[source]=1;
        back[used++]=target; reverse[target]=0;
        while(left+right<budget && head<touchedCount && bh<used){
            boolean forward=touchedCount-head<=used-bh;
            int[] order=forward?queue:back,d=forward?distances:reverse,other=forward?reverse:distances;
            int end=forward?touchedCount:used,tail=end,depth=forward?++left:++right;
            boolean hit=false;
            for(int j=forward?head:bh;j<end;j++){
                int v=order[j];
                for(int i=0;i<lattice.degree(v);i++){
                    if(!lattice.isEdgeActive(lattice.edgeId(v,i)))continue;
                    int w=lattice.neighbor(v,i);
                    if(d[w]<0){
                        d[w]=depth; order[tail++]=w;
                        if(forward)copy(w,v);
                        if(other[w]>=0)hit=true;
                    }else if(forward && d[w]==depth)add(w,v);
                }
            }
            if(forward){head=end;touchedCount=tail;}else{bh=end;used=tail;}
            if(!hit)continue;
            // Propagate prefix counts from all contact vertices through decreasing reverse layers.
            for(int j=used-1;j>=0;j--){
                int v=back[j];
                if(distances[v]<0 || reverse[v]==0)continue;
                for(int i=0;i<lattice.degree(v);i++){
                    if(!lattice.isEdgeActive(lattice.edgeId(v,i)))continue;
                    int w=lattice.neighbor(v,i);
                    if(reverse[w]!=reverse[v]-1)continue;
                    if(distances[w]<0){
                        distances[w]=distances[v]+1; queue[touchedCount++]=w; copy(w,v);
                    }else add(w,v);
                }
            }
            if(distances[target]!=left+right)throw new AssertionError();
            return left+right;
        }
        return -1;
    }
    private int[] selectPath(
            int source,
            int target,
            int targetDistance,
            RandomGenerator randomGenerator) {
        int[] edgeIds = new int[targetDistance];
        int current = target;

        for (int pathIndex = targetDistance - 1; pathIndex >= 0; pathIndex--) {
            int predecessorDistance = distances[current] - 1;
            BigInteger totalWeight = BigInteger.ZERO;

            for (int i = 0; i < lattice.degree(current); i++) {
                int edgeId = lattice.edgeId(current, i);
                int neighbor = lattice.neighbor(current, i);
                if (lattice.isEdgeActive(edgeId) && distances[neighbor] == predecessorDistance) {
                    totalWeight = totalWeight.add(count(neighbor));
                }
            }

            BigInteger draw = randomBelow(totalWeight, randomGenerator);
            int selectedPredecessor = -1;
            int selectedEdgeId = -1;
            for (int i = 0; i < lattice.degree(current); i++) {
                int edgeId = lattice.edgeId(current, i);
                int neighbor = lattice.neighbor(current, i);
                if (!lattice.isEdgeActive(edgeId) || distances[neighbor] != predecessorDistance) {
                    continue;
                }

                BigInteger weight = count(neighbor);
                if (draw.compareTo(weight) < 0) {
                    selectedPredecessor = neighbor;
                    selectedEdgeId = edgeId;
                    break;
                }
                draw = draw.subtract(weight);
            }

            if (selectedPredecessor < 0) {
                throw new IllegalStateException("failed to select a shortest-path predecessor");
            }
            edgeIds[pathIndex] = selectedEdgeId;
            current = selectedPredecessor;
        }

        if (current != source) {
            throw new IllegalStateException("selected path does not end at source");
        }
        return edgeIds;
    }

    /** Returns a uniform integer in {@code [0, upperBound)} using rejection sampling. */
    private BigInteger randomBelow(BigInteger upperBound, RandomGenerator randomGenerator) {
        if (upperBound.signum() <= 0) {
            throw new IllegalStateException("shortest-path weight must be positive");
        }

        int bitLength = upperBound.bitLength();
        int byteLength = (bitLength + 7) / 8;
        if (randomBytes.length < byteLength) {
            randomBytes = new byte[byteLength];
        }

        int leadingUnusedBytes = randomBytes.length - byteLength;
        int excessBits = byteLength * 8 - bitLength;
        BigInteger candidate;
        do {
            randomGenerator.nextBytes(randomBytes);
            Arrays.fill(randomBytes, 0, leadingUnusedBytes, (byte) 0);
            randomBytes[leadingUnusedBytes] &= (byte) (0xff >>> excessBits);
            candidate = new BigInteger(1, randomBytes);
        } while (candidate.compareTo(upperBound) >= 0);
        return candidate;
    }

    /** Number of distinct vertices discovered by the most recent BFS, including its source. */
    int lastSearchVisitedVertices() {
        return touchedCount;
    }

    private void clearPreviousSearch() {
        for (int i = 0; i < touchedCount; i++) {
            int vertex = queue[i];
            distances[vertex] = -1;
            pathCounts[vertex] = null;
        }
        touchedCount = 0; while(used>0)reverse[back[--used]]=-1;
    }

    private void validateInputs(
            int source, int target, int budget, RandomGenerator randomGenerator) {
        int vertexCount = lattice.vertexCount();
        if (source < 0 || source >= vertexCount) {
            throw new IllegalArgumentException("source out of range: " + source);
        }
        if (target < 0 || target >= vertexCount) {
            throw new IllegalArgumentException("target out of range: " + target);
        }
        if (source == target) {
            throw new IllegalArgumentException("source and target must be different");
        }
        if (budget < 1) {
            throw new IllegalArgumentException("budget must be at least 1");
        }
        if (randomGenerator == null) {
            throw new IllegalArgumentException("randomGenerator must not be null");
        }
    }
}
