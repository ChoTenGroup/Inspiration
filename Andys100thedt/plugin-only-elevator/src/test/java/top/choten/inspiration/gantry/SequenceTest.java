package top.choten.inspiration.gantry;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

final class SequenceTest {
    @Test void noStepOrDropBetweenSuccessiveRows() {
        for (boolean up : new boolean[]{true, false}) {
            var path = Sequence.journey(up);
            assertEquals(up ? 212 : 232, path.size());
            assertTrue(path.subList(path.size() - 22, path.size()).stream()
                    .allMatch(f -> f.deck() == path.getLast().deck()));
            assertEquals(up ? 64 : 68.5, path.getFirst().deck());
            assertEquals(up ? 68.5 : 64, path.getLast().deck());
            int changes = 0;
            var last = path.getFirst();
            for (var frame : path) {
                double d = (frame.deck() - last.deck()) * (up ? 1 : -1);
                assertTrue(d >= 0 && d < .063);
                if (frame.base() != last.base()) {
                    assertEquals(0, d, 1e-8);
                    assertEquals(up ? 1 : -1, frame.base() - last.base());
                    changes++;
                } else assertTrue(Math.abs(frame.percent() - last.percent()) <= 4);
                last = frame;
            }
            assertEquals(4, changes);
        }
    }

    @Test void descentReservesEnoughTimeForEachReceiver() {
        var down = Sequence.journey(false);
        assertEquals(6, down.stream().filter(f -> f.base() == 63 && f.percent() == 4).count());
        assertTrue(down.stream().takeWhile(Sequence.Frame::covered).count() >= 10);
        for (int y = 63; y < 67; y++) {
            int target = y;
            long lead = down.stream().takeWhile(f -> f.base() != target).filter(f -> f.reserve() == target).count();
            assertTrue(lead >= 20, "Not enough time to pre-open row at " + target);
        }
        assertTrue(down.stream().noneMatch(Sequence.Frame::canCross));
    }

    @Test void aTwoHighCrossingOpensBeforeDocking() {
        var up = Sequence.journey(true);
        var open = up.stream().dropWhile(f -> !f.canCross()).toList();
        assertEquals(86, open.size());
        assertEquals(67, open.getFirst().deck());
        for (var frame : open) {
            assertTrue(frame.canCross());
            assertTrue(frame.base() >= 66);
            assertEquals(0, frame.reserve());
        }
    }
}
