package top.choten.inspiration.lift;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static top.choten.inspiration.lift.Bay.*;
import static top.choten.inspiration.lift.Kinematics.*;

class DriveTest {
    @Test void normalSpeedMeetsBothStops() {
        verify(RamProfile.NORMAL, .15);
        assertEquals(72, RamProfile.NORMAL.duration(0));
        assertEquals(108, RamProfile.NORMAL.duration(1));
    }

    @Test void slowSpeedLimitsJumpsAndMeetsBothStops() {
        verify(RamProfile.SLOW, .0472);
        assertEquals(133, RamProfile.SLOW.duration(0));
        assertEquals(135, RamProfile.SLOW.duration(1));
    }

    @Test void pulsedAscentAllowsThreeRestTicksAndReturnsAtSlowSpeed() {
        var pulse = RamProfile.PULSE;
        verify(pulse, .142);
        assertEquals(192, pulse.duration(0));
        assertEquals(RamProfile.SLOW.duration(1), pulse.duration(1));
        int last = 0, strokes = 0;
        for (int t = 1; t <= pulse.duration(0); t++) {
            assertEquals(RamProfile.SLOW.surface(1, t), pulse.surface(1, t));
            if (pulse.surface(0, t) > pulse.surface(0, t - 1)) {
                assertTrue(t - last >= 4);
                last = t;
                strokes++;
            }
        }
        assertEquals(44, strokes);
    }

    @Test void backingTrailsOnTheWayUpAndClearsTheWayDown() {
        for (var drive : RamProfile.values()) for (int from = 0; from <= 1; from++) {
            int last = (int) E.feet(from);
            for (int t = 0; t <= drive.duration(from) + Controller.SETTLE; t++) {
                int y = drive.backing(from, t);
                assertTrue(y >= 64 && y <= 68 && y <= drive.surface(from, t));
                assertTrue(Math.abs(y - last) <= 1 && (1 - 2 * from) * (y - last) >= 0);
                if (last != y && from == 0) assertTrue(y <= drive.surface(from, t - 8) - .03);
                if (from == 1) assertTrue(y <= drive.surface(from, t + 4));
                last = y;
            }
            assertEquals((int) E.feet(1 - from), last);
        }
    }

    private void verify(RamProfile profile, double maxStep) {
        for (int from : new int[]{0, 1}) {
            int l = profile.lower(from, 0), u = profile.upper(from, 0);
            for (int t = 1; t <= profile.duration(from) + Controller.SETTLE; t++) {
                int l2 = profile.lower(from, t), u2 = profile.upper(from, t);
                assertTrue(0 <= l2 && l2 <= 100 && 0 <= u2 && u2 <= 50);
                // Leaves margin against the stock shell's maximum increment of .05 per tick.
                assertTrue(Math.abs(l2 - l) <= 4 && Math.abs(u2 - u) <= 4);
                assertTrue(l2 == 100 || u2 == 0, "premature higher shell");
                assertTrue(Math.abs(profile.surface(from, t) - profile.surface(from, t - 1)) <= maxStep);
                assertTrue((profile.surface(from, t) - profile.surface(from, t - 1)) * (1 - 2 * from) >= 0);
                if (from == 1) assertTrue(profile.surface(from, t - 1) - profile.surface(from, t) <= .078);
                l = l2;
                u = u2;
            }
            int swap = profile.handoff(from);
            for (int t = swap - 3; t <= (from == 0 ? swap + 3 : swap); t++)
                assertEquals(67, profile.surface(from, t));
            assertEquals(E.feet(from), profile.surface(from, 0));
            assertEquals(E.feet(1 - from), profile.surface(from, profile.duration(from)));
        }
        for (int t = 0; t <= RamProfile.UNCOVER; t++) assertEquals(68.5, profile.surface(1, t));
    }

    @Test void steppingMovesExactlyNineTimesWithoutCuttingThroughDeck() {
        for (int from : new int[]{0, 1}) {
            int count = 0;
            for (int t = 1; t <= Controller.TRAVEL; t++) {
                double delta = surface(C, from, t, RamProfile.NORMAL) - surface(C, from, t - 1, RamProfile.NORMAL);
                if (delta != 0) {
                    count++;
                    assertEquals(from == 0 ? .5 : -.5, delta);
                    assertEquals(from == 0 ? LIFT_AT : 1, t % STEP);
                }
            }
            assertEquals(9, count);
        }
    }

    @Test void clientCanClearTheStepForSeveralTicksBeforeLanding() {
        double y = 0;
        double v = KICK;
        for (int t = 1; t <= STEP; t++) {
            y += v;
            v = (v - .08) * DRAG;
            // Impulse sent on tick 1. At tick 6, reports can be 0..3 ticks late.
            if (t >= LIFT_AT - 1 - 3 && t <= LIFT_AT) assertTrue(y > .5 && y < .71, "t=" + t);
            if (t == STEP - 1) assertTrue(y < .5);
        }
    }

    @Test void constantVelocityAndGravityBalanceOverActualStroke() {
        for (int from : new int[]{0, 1}) {
            double position = D.feet(from);
            double velocity = (D.feet(1 - from) - position) / GLIDE;
            double g = gravityFor(velocity);
            for (int i = 1; i <= GLIDE; i++) {
                position += velocity;
                velocity = (velocity - g) * DRAG;
                assertEquals(surface(D, from, WARMUP + i, RamProfile.NORMAL), position, 1e-8);
            }
            assertEquals(D.feet(1 - from), position, 1e-8);
        }
    }

    @Test void gateAndDeckHaveDisjointInterior() {
        for (var bay : values()) {
            assertTrue(bay.inside(bay.center(), .5));
            assertFalse(bay.inside(bay.center(), 2));
            assertFalse(bay.inside(bay.center() - 1.5, .5));
            assertFalse(bay.inside(bay.center() + 1.5, .5));
            assertEquals(69, bay.threshold(1));
        }
    }
}
