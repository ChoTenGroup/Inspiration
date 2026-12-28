package top.choten.inspiration.multi;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

final class SequenceTest {
    @Test void allTwelveRoutesMeetTheirStopsWithoutSteps() {
        for (double middle : new double[]{66, 66.5}) {
            var plan = new Sequence(middle);
            for (int from = 0; from < 3; from++) for (int to = 0; to < 3; to++) {
                if (from == to) continue;
                var path = plan.route(from, to);
                var prev = path.getFirst();
                assertEquals(plan.y(from), prev.deck());
                assertEquals(plan.y(to), path.getLast().deck());
                double goal = plan.y(to);
                assertTrue(path.subList(path.size() - 22, path.size()).stream().allMatch(f -> f.deck() == goal));
                for (var f : path) {
                    double d = (f.deck() - prev.deck()) * Integer.signum(to - from);
                    assertTrue(d >= 0 && d <= .063, from + "→" + to + " at " + f);
                    if (f.base() != prev.base()) {
                        assertEquals(0, d, 1e-8);
                        assertEquals(Integer.signum(to - from), f.base() - prev.base());
                        if (from > to) assertEquals(f.base(), prev.reserve());
                    } else assertTrue(Math.abs(f.percent() - prev.percent()) <= 4);
                    prev = f;
                }
            }
        }
    }

    @Test void everyExchangeHasTimeToOpenBeforeThePreviousSurfaceGoesAway() {
        for (double middle : new double[]{66, 66.5}) {
            var plan = new Sequence(middle);
            for (int from = 0; from < 3; from++) for (int to = 0; to < 3; to++) {
                if (from == to) continue;
                var path = plan.route(from, to);
                int n = (int)path.stream().takeWhile(f -> f.cap() > 0).count();
                var start = path.getFirst();
                assertTrue(n >= Math.ceil(start.percent() / 5.));
                assertEquals(plan.y(from), path.get(n).support(), .00001);
                assertEquals(0, path.get(n).cap());
                if (from < to) assertTrue(path.stream().noneMatch(f -> f.reserve() != 0));
                else {
                    int last = path.getLast().base();
                    for (int base = last; base < start.base(); base++) {
                        final int y = base;
                        long lead = path.stream().takeWhile(f -> f.base() != y).filter(f -> f.reserve() == y).count();
                        assertTrue(lead >= 20, "Receiver " + y);
                    }
                    if (path.getLast().percent() == 0)
                        assertEquals(6, path.stream().filter(f -> f.base() == last && f.percent() == 4).count());
                }
            }
        }
    }

    @Test void midTripDiversionsShareAnIdenticalPrefixIncludingTheReserve() {
        for (double y : new double[]{66, 66.5}) for (int start : new int[]{0, 2}) {
            var plan = new Sequence(y);
            int n = plan.deadline(start);
            assertTrue(n > 30);
            assertEquals(plan.route(start, 1).subList(0, n + 8), plan.route(start, 2 - start).subList(0, n + 8));
        }
    }

    @Test void extraRestBetweenPushesNeverChangesTheDescentOrTheLanding() {
        for (double mid : new double[]{66., 66.5}) {
            var normal = new Sequence(mid);
            var pulse = new Sequence(mid, true);
            for (int a = 0; a < 2; a++) for (int b = a+1; b <= 2; b++) {
                assertEquals(normal.route(b, a), pulse.route(b, a));
                var frames = pulse.route(a, b);
                int extra = (int)((pulse.y(b)-pulse.y(a)) * 72);
                assertEquals(normal.route(a, b).size() + extra, frames.size());
                int lastPush = -4;
                for (int j = 1; j < frames.size(); j++) {
                    double step = frames.get(j).deck() - frames.get(j-1).deck();
                    assertTrue(step >= 0 && step <= .063);
                    if (step > 0) {
                        assertTrue(j - lastPush >= 4, "Insufficient time to land");
                        lastPush = j;
                    }
                }
                assertEquals(pulse.y(b), frames.getLast().deck());
            }
            assertEquals(mid == 66. ? 213 : 274, pulse.deadline(0));
            assertEquals(81, pulse.deadline(2));
        }
    }

    @Test void badConfigurationAndInvalidJourneysFailImmediately() {
        var plan = new Sequence(66.5);
        assertThrows(IllegalArgumentException.class, () -> new Sequence(66.4));
        assertThrows(IllegalArgumentException.class, () -> plan.route(-1, 1));
        assertThrows(IllegalArgumentException.class, () -> plan.route(1, 1));
        assertThrows(IllegalArgumentException.class, () -> plan.route(1, 3));
    }
}
