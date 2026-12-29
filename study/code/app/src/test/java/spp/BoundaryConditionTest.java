package spp;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;

class BoundaryConditionTest {
    @Test
    void supportsProductionPeriodicAndHistoricalOpenBoundary() {
        assertArrayEquals(
                new BoundaryCondition[] {BoundaryCondition.OPEN, BoundaryCondition.PERIODIC}, BoundaryCondition.values());
    }
}
