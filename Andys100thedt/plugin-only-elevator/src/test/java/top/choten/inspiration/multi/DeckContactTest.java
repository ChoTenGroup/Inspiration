package top.choten.inspiration.multi;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

final class DeckContactTest {
    private final DeckContact history = new DeckContact();

    private boolean seam(double y, double next) {
        return history.fits(70.611017, y, 5.6, 70.705125, next, 5.6);
    }

    @Test void twoObservedCrossingsIncludingClientInterpolation() {
        for (double y : new double[]{64.259118, 64.3159, 64.360464, 64.406266, 64.4529, 64.5,
                64.547052, 64.593687, 64.63949}) history.sample(y);
        assertTrue(seam(64.360464, 64.437320));
        history.sample(64.698537);
        assertTrue(seam(64.360464, 64.406266));
        assertFalse(seam(64.360464, 64.439));
    }

    @Test void actualPeekPercentagesOnly() {
        for (int p = 0; p <= 100; p++) {
            double y = 66 + .5 * (1 - Math.cos(Math.PI * p / 100));
            assertTrue(DeckContact.reachable(y), "peek " + p);
            assertTrue(DeckContact.reachable(y - .00004), "float rounding " + p);
        }
        assertFalse(DeckContact.reachable(66.333333));
        assertFalse(DeckContact.reachable(Double.NaN));
        assertFalse(DeckContact.reachable(Double.POSITIVE_INFINITY));
    }

    @Test void theDeckMustHaveReachedThatHeightRecently() {
        assertFalse(seam(64, 64));
        history.sample(64);
        assertFalse(seam(64, 64.002219));
        for (int i = 0; i < 9; i++) history.sample(64.002219);
        assertTrue(seam(64, 64));
        history.sample(64.002219);
        assertFalse(seam(64, 64));
        history.reset();
        assertFalse(seam(64.002219, 64.002219));
        history.sample(66.5);
        assertFalse(seam(64, 64));
    }

    @Test void noMovementAcrossAShaftWallOrBelowTheDeck() {
        history.sample(67);
        assertTrue(DeckContact.inside(70.30000001, 7.6999999));
        assertTrue(DeckContact.inside(72.69999999, 5.3000001));
        for (double x : new double[]{69.7, 70.299, 72.701, 73.2, Double.NaN}) {
            assertFalse(DeckContact.inside(x, 6.5));
        }
        for (double z : new double[]{4.99, 5.299, 7.701, 8.01, Double.NaN}) assertFalse(DeckContact.inside(71.5, z));
        assertFalse(history.fits(70.2, 67, 6, 70.3, 67, 6));
        assertFalse(history.fits(72.6, 67, 7.6, 72.7, 67, 7.8));
        assertFalse(history.fits(71, 64, 6, 71, 64, 6));
        assertFalse(history.fits(71, 67, 6, 71.25, 67, 6.25));
        assertFalse(history.fits(71, 67, 6, 71, Double.NaN, 6));
    }

    @Test void rejectLargeDisplacementsEvenAtExactHeights() {
        history.sample(64);
        history.sample(64.5);
        assertFalse(seam(64, 64));
        assertFalse(seam(64.2, 64.5));
        assertFalse(seam(64.9, 64.5));
        assertTrue(seam(64.47, 64.5));
    }
}
