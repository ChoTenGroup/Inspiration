package top.choten.inspiration.multi;

import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static top.choten.inspiration.multi.MultiInterlock.Phase.*;
import static top.choten.inspiration.multi.MultiInterlock.Reply.*;

final class MultiInterlockTest {
    private static void depart(MultiInterlock c) {
        while (c.phase() == WAIT || c.phase() == LOCK) c.sense(false);
        assertEquals(MOVE, c.phase());
    }

    private static void arrive(MultiInterlock c, int stop) {
        while (c.phase() == MOVE) c.advance();
        assertEquals(LEVEL, c.phase());
        assertEquals(stop, c.floor());
        for (int i = 0; i < MultiInterlock.SETTLE; i++) c.settle();
        assertTrue(c.doorsOpen());
    }

    @Test void directServiceDoesNotOpenAtTheMiddle() {
        var c = new MultiInterlock(new Sequence(66.5));
        assertEquals(ACCEPTED, c.request(2));
        depart(c);
        while (c.phase() == MOVE) {
            assertEquals(0, c.floor());
            assertEquals(2, c.destination());
            assertFalse(c.doorsOpen());
            c.advance();
        }
        arrive(c, 2);
        assertEquals(OPEN, c.phase());
    }

    @Test void requestAtEachTickIsEitherServedOnTheWayOrRetainedForTheReturn() {
        for (double mid : new double[]{66, 66.5}) for (int from : new int[]{0, 2})
        for (boolean pulse : new boolean[]{false, true}) {
            var plan = new Sequence(mid, pulse);
            var direct = plan.route(from, 2 - from);
            for (int t = 0; t < direct.size(); t++) {
                var c = new MultiInterlock(plan);
                if (from == 2) {
                    c.request(2);
                    depart(c);
                    arrive(c, 2);
                }
                c.request(2 - from);
                depart(c);
                for (int i = 0; i < t; i++) c.advance();
                boolean early = t <= plan.deadline(from);
                assertEquals(early ? INSERTED : QUEUED, c.request(1));
                assertEquals(ALREADY, c.request(1));
                assertEquals(ALREADY, c.request(2 - from));
                int next = early ? 2 - from : 1;
                assertEquals(List.of(next), c.queued());
                assertEquals(direct.get(t), c.frame());
                arrive(c, early ? 1 : 2 - from);
                assertEquals(WAIT, c.phase());
                assertEquals(next, c.destination());
                assertEquals(MultiInterlock.DWELL + MultiInterlock.NOTICE, c.remaining());
                depart(c);
                arrive(c, next);
                assertEquals(OPEN, c.phase());
            }
        }
    }

    @Test void blockedDoorAndLateRequestReopenWithoutLosingDestination() {
        var c = new MultiInterlock(new Sequence(66));
        c.request(1);
        for (int turn = 0; turn < 3; turn++) {
            for (int i = 0; i < 70; i++) c.sense(true);
            assertTrue(c.doorsOpen());
            while (c.phase() == WAIT) c.sense(false);
            assertEquals(LOCK, c.phase());
            for (int i = 0; i < MultiInterlock.VERIFY - 1; i++) c.sense(false);
            if (turn == 2) assertEquals(REOPENED, c.request(0));
            else c.sense(true);
            assertTrue(c.doorsOpen());
            assertEquals(1, c.destination());
        }
        depart(c);
        arrive(c, 1);
    }

    @Test void fullQueueServesOriginalDestinationBeforeReversing() {
        var c = new MultiInterlock(new Sequence(66.5));
        c.request(2);
        depart(c);
        assertEquals(QUEUED, c.request(0));
        assertEquals(INSERTED, c.request(1));
        assertEquals(List.of(2, 0), c.queued());
        arrive(c, 1);
        depart(c);
        arrive(c, 2);
        depart(c);
        arrive(c, 0);
    }

    @Test void noRequestIsLostOrDuplicatedAcrossRandomHistories() {
        var random = new Random(449895717);
        var c = new MultiInterlock(new Sequence(66.5));
        boolean[] calls = new boolean[3];
        for (int i = 0; i < 100_000; i++) {
            if (i < 98_000 && random.nextInt(26) == 0) {
                int next = random.nextInt(3);
                var reply = c.request(next);
                if (reply != HERE && reply != REOPENED) calls[next] = true;
            }
            switch (c.phase()) {
                case WAIT, LOCK -> c.sense(i < 98_000 && random.nextInt(65) == 0);
                case MOVE -> c.advance();
                case LEVEL -> c.settle();
                case OPEN -> { }
                default -> fail();
            }
            if (c.doorsOpen()) calls[c.floor()] = false;
            if (c.phase() == LEVEL) calls[c.floor()] = false;
            for (int k = 0; k < 3; k++) assertEquals(calls[k], c.queued().contains(k) || c.destination() == k);
            assertEquals(c.queued().size(), c.queued().stream().distinct().count());
            assertFalse(c.queued().contains(c.destination()));
        }
        assertEquals(OPEN, c.phase());
    }

    @Test void stopRejectsCommandsAndClearsQueue() {
        var c = new MultiInterlock(new Sequence(66));
        assertEquals(INVALID, c.request(-1));
        assertEquals(INVALID, c.request(3));
        assertEquals(HERE, c.request(0));
        c.request(2);
        c.request(1);
        depart(c);
        c.stop();
        assertTrue(c.queued().isEmpty());
        assertEquals(-1, c.destination());
        assertEquals(MultiInterlock.Reply.FAULT, c.request(1));
        assertFalse(c.doorsOpen());
    }
}
