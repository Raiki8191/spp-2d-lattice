package spp;

/** Boundary conditions supported by the lattice model. */
public enum BoundaryCondition {
    /** Historical open boundary, retained for explicit regression fixtures. */
    OPEN,
    /** Standard square torus; the production research boundary condition. */
    PERIODIC;

    public String metadataName() {
        return this == PERIODIC ? "PBC" : "OBC";
    }

    public long initialEdgeCount(int sideLength) {
        if (sideLength < (this == PERIODIC ? 3 : 1)) {
            throw new IllegalArgumentException(this == PERIODIC
                    ? "PBC requires L >= 3 (simple degree-four square torus)"
                    : "OBC requires L >= 1");
        }
        return this == PERIODIC ? 2L * sideLength * sideLength
                : 2L * sideLength * (sideLength - 1L);
    }
}
