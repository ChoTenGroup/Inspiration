package top.choten.inspiration.lift;

import java.util.Random;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static top.choten.inspiration.lift.Controller.*;
import static top.choten.inspiration.lift.Controller.Phase.*;
import static top.choten.inspiration.lift.Controller.Reply.*;

class ControllerTest {
    private static void ticks(Controller c, int n) {
        for (int i = 0; i < n; i++) c.tick(false);
    }
    private static Controller start() {
        var c = new Controller(Bay.A, 0, true);
        assertEquals(ACCEPTED, c.request(1));
        ticks(c, WARNING + DOOR);
        assertEquals(RUN, c.phase());
        return c;
    }

    @Test void identicalCallsDoNotDelayDeparture() {
        var c = new Controller(Bay.B, 1, true);
        assertEquals(ACCEPTED, c.request(0));
        for (int i = 0; i < WARNING + DOOR; i++) {
            assertEquals(ALREADY, c.request(0));
            c.tick(false);
        }
        assertEquals(RUN, c.phase());
        ticks(c, TRAVEL + SETTLE + DOOR);
        assertEquals(0, c.floor());
        assertEquals(OPEN, c.phase());
    }

    @Test void holdAndPinchProtection() {
        var c = new Controller(Bay.C, 0, true);
        c.request(1);
        for (int i = 0; i < 200; i++) c.tick(true);
        assertEquals(OPEN, c.phase());
        ticks(c, WARNING + DOOR - 2);
        assertEquals(CLOSING, c.phase());
        c.tick(true);
        assertEquals(OPENING, c.phase());
        ticks(c, DOOR + 200);
        assertEquals(OPEN, c.phase());
        assertFalse(c.pending());
        assertEquals(0, c.floor());
    }

    @Test void queuedReturnWaitsForPassengers() {
        var c = start();
        assertEquals(QUEUED, c.request(0));
        assertEquals(ALREADY, c.request(0));
        assertEquals(ALREADY, c.request(1));
        ticks(c, TRAVEL + SETTLE + DOOR + DWELL - 1);
        assertEquals(OPEN, c.phase());
        assertEquals(1, c.floor());
        ticks(c, 1);
        assertEquals(CLOSING, c.phase());
        ticks(c, DOOR + TRAVEL + SETTLE + DOOR);
        assertEquals(0, c.floor());
        assertEquals(OPEN, c.phase());
        assertFalse(c.pending());
    }

    @Test void powerCutCancelsPendingButFinishesCommittedTrip() {
        for (int cut = 0; cut < WARNING + DOOR + TRAVEL + SETTLE + DOOR; cut++) {
            var c = new Controller(Bay.D, 0, true);
            c.request(1);
            ticks(c, cut);
            if (c.phase() == RUN) c.request(0);
            c.power(false);
            assertEquals(NO_POWER, c.request(0));
            ticks(c, 300);
            assertEquals(cut < WARNING + DOOR ? 0 : 1, c.floor(), "cut=" + cut);
            assertEquals(OPEN, c.phase());
            assertFalse(c.pending());
            c.power(true);
            assertEquals(ACCEPTED, c.request(1 - c.floor()));
        }
    }

    @Test void repeatedRandomOperationsNeverMoveWithOpenDoors() {
        Random random = new Random(449895717);
        var c = new Controller(Bay.E, 0, true);
        for (int i = 0; i < 100_000; i++) {
            if (random.nextInt(91) == 1) c.power(!c.powered());
            if (random.nextInt(18) == 0) c.request(random.nextInt(2));
            int floor = c.floor();
            var before = c.phase();
            boolean blocked = random.nextInt(22) == 0;
            c.tick(blocked);
            assertTrue(c.aperture() >= 0 && c.aperture() <= DOOR);
            if (c.phase() == RUN || c.phase() == DOCKING) assertEquals(0, c.aperture());
            if (c.phase() == OPEN) assertEquals(DOOR, c.aperture());
            if (before != RUN && c.phase() == RUN) {
                assertTrue(c.powered());
                assertFalse(blocked);
            }
            if (c.floor() != floor) {
                assertEquals(RUN, before);
                assertEquals(DOCKING, c.phase());
            }
        }
    }

    @Test void allProfilesReachBothStopsExactlyAndStayMonotonic() {
        for (var bay : Bay.values()) for (int f = 0; f <= 1; f++) {
            double prev = bay.feet(f);
            int length = bay == Bay.E ? RamProfile.NORMAL.duration(f) : TRAVEL;
            for (int t = 0; t <= length + SETTLE; t++) {
                double y = Kinematics.surface(bay, f, t, RamProfile.NORMAL);
                assertTrue(f == 0 ? y >= prev : y <= prev);
                if (t == 0) assertEquals(bay.feet(f), y);
                if (t >= length) assertEquals(bay.feet(1 - f), y);
                prev = y;
            }
        }
    }

    @Test void speedIsLockedFromRequestUntilOpen() {
        assertFalse(new Controller(Bay.B, 0, true).speed(RamProfile.SLOW));
        var e = new Controller(Bay.E, 0, true);
        for (var profile : RamProfile.values()) for (int f = 0; f < 2; f++) {
            assertTrue(e.speed(profile));
            assertEquals(ACCEPTED, e.request(1 - f));
            int duration = WARNING + DOOR + profile.duration(f) + SETTLE + DOOR;
            for (int i = 0; i < duration; i++) {
                for (var proposed : RamProfile.values()) assertFalse(e.speed(proposed));
                e.tick(false);
            }
            assertEquals(OPEN, e.phase());
            assertEquals(1 - f, e.floor());
            assertEquals(profile, e.profile());
        }
        e.reset(0, true);
        assertEquals(RamProfile.NORMAL, e.profile());
    }

    @Test void predictHalfStepAndConstantSpeed() {
        double y = 0, v = Kinematics.KICK;
        for (int i = 0; i < 3; i++) {
            y += v;
            v = (v - .08) * Kinematics.DRAG;
        }
        assertTrue(y >= .5 && y < .7);
        for (double speed : new double[] {-.0625, .0625}) {
            double g = Kinematics.gravityFor(speed);
            assertEquals(speed, (speed - g) * Kinematics.DRAG, 1e-9);
        }
    }
}
