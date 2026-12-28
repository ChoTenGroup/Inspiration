package top.choten.inspiration.gantry;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static top.choten.inspiration.gantry.Interlock.Phase.*;

final class InterlockTest {
    private final Interlock lock = new Interlock();

    private void clear(int ticks) {
        for (int i = 0; i < ticks; i++) lock.sense(false);
    }

    @Test void cannotStartOverAPedestrianOrSqueezeOneInAnEntrance() {
        assertTrue(lock.request(true));
        clear(Interlock.NOTICE + Interlock.VERIFY);
        lock.dock();
        for (int i = 0; i < 8; i++) lock.settle();
        assertTrue(lock.high());
        assertTrue(lock.request(false));
        for (int i = 0; i < 500; i++) {
            lock.sense(true);
            assertTrue(lock.doorsOpen());
            assertEquals(WAIT, lock.phase());
        }
        clear(Interlock.NOTICE - 1);
        lock.sense(true);
        clear(Interlock.NOTICE - 1);
        assertEquals(WAIT, lock.phase());
        clear(1);
        assertEquals(LOCK, lock.phase());
        assertFalse(lock.doorsOpen());
        clear(Interlock.VERIFY - 1);
        lock.sense(true);
        assertEquals(WAIT, lock.phase());
        assertTrue(lock.doorsOpen());
        clear(Interlock.NOTICE + Interlock.VERIFY);
        assertEquals(MOVE, lock.phase());
    }

    @Test void noReversalOrOpeningBetweenLandings() {
        assertFalse(lock.request(false));
        assertTrue(lock.request(true));
        clear(Interlock.NOTICE + Interlock.VERIFY);
        assertEquals(MOVE, lock.phase());
        lock.sense(true);
        assertEquals(MOVE, lock.phase());
        assertFalse(lock.request(false));
        lock.dock();
        assertFalse(lock.doorsOpen());
        assertEquals(SETTLE, lock.phase());
        for (int i = 0; i < 8; i++) lock.settle();
        assertEquals(OPEN, lock.phase());
        assertTrue(lock.doorsOpen());
        assertFalse(lock.request(true));
        assertTrue(lock.request(false));
    }
}
