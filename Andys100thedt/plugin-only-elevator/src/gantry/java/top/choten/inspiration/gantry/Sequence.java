package top.choten.inspiration.gantry;

import java.util.ArrayList;
import java.util.List;

/**
 * Five one-block rows of nine unscaled shells. A row is fully open at the same
 * height as the closed row above it. Only one row at a time lifts the deck.
 */
final class Sequence {
    static final int LOW = 63, HIGH = 67;
    private static final int FULL = 32, REST = 7;

    record Frame(int base, int percent, int reserve, boolean covered) {
        double support() {
            return base + 1 + .5 * (1 - Math.cos(Math.PI * percent / 100));
        }
        double deck() { return covered ? 68.5 : support(); }
        boolean canCross() { return base >= 66 && reserve == 0; }
    }

    static List<Frame> journey(boolean up) {
        List<Frame> frames = new ArrayList<>();
        for (int base = up ? LOW : HIGH; base >= LOW && base <= HIGH; base += up ? 1 : -1) {
            int steps = base == HIGH ? FULL / 2 : FULL;
            // Prepare the next lower row in parallel with descent. At most 20 ticks to open.
            int reserve = !up && base > LOW ? base - 1 : 0;
            int warmup = up ? (base == LOW ? 4 : 1) : (base == HIGH ? 24 : 1);
            // A stationary vanilla client can wait up to 20 ticks between position reports.
            int hold = REST + (base == (up ? HIGH : LOW) ? 20 : 0);
            for (int t = -warmup; t <= steps + hold; t++) {
                int pos = Math.clamp(t, 0, steps);
                int percent = Math.round(100f * (up ? pos : steps - pos) / FULL);
                // Let clients see 4% for several ticks before the final close. A skipped 3%
                // target can otherwise give a 6 -> 1 -> 0 animation and a stale 0.000246 gap.
                if (!up && base == LOW && t >= steps - 1 && t < steps + 5) percent = 4;
                frames.add(new Frame(base, percent, reserve, !up && base == HIGH && t < 0));
            }
        }
        return List.copyOf(frames);
    }

    private Sequence() {}
}
