package top.choten.inspiration.lift;

import java.util.Arrays;

/** Hitbox targets are integer peek percentages. All drives hand over at exactly Y67. */
enum RamProfile {
    NORMAL("常速", .078, 0),
    SLOW("慢速", .0472, 1),
    PULSE("间歇", .0472, 4);

    static final int UNCOVER = 13;
    private static final int START = 4;
    final String label;
    private final int[] downHigh, downLow, upHigh, upLow;

    RamProfile(String label, double step, int interval) {
        this.label = label;
        // Gravity alone must follow the retracting platform. One grounded tick falls .08 * .98.
        downHigh = retract(50, step);
        downLow = retract(100, step);
        // Normal ascent can be quicker because the shell physically pushes upwards.
        upLow = ascent(downLow, interval, 36);
        upHigh = ascent(downHigh, interval, 20);
    }

    private static int[] ascent(int[] descent, int interval, int fastTicks) {
        if (interval == 0) return extend(descent[0], fastTicks);
        if (interval == 1) return reverse(descent);
        // Each shell push can clear the vanilla on-ground flag. Hold the same
        // height for the next three ticks to give the rider time to land.
        int[] targets = reverse(retract(descent[0], .142));
        int[] path = new int[1 + (targets.length - 1) * interval];
        for (int i = 0; i < path.length; i++) path[i] = targets[i / interval];
        return path;
    }

    private static int[] retract(int start, double step) {
        int[] values = new int[start + 1];
        values[0] = start;
        int size = 1;
        for (int p = start; p > 0;) {
            int next = Math.max(0, p - 4);
            while (height(p) - height(next) > step) next++;
            if (next == p) throw new IllegalStateException("Unreachable descent profile");
            values[size++] = next;
            p = next;
        }
        return Arrays.copyOf(values, size);
    }

    private static int[] extend(int end, int duration) {
        int[] values = new int[duration + 1];
        for (int t = 0; t <= duration; t++) values[t] = (int) Math.round(end * (t / (double) duration));
        return values;
    }

    private static int[] reverse(int[] path) {
        int[] reversed = new int[path.length];
        for (int i = 0; i < path.length; i++) reversed[i] = path[path.length - 1 - i];
        return reversed;
    }

    private static double height(int percent) {
        return (1 - Math.cos(Math.PI * percent / 100.0)) * 1.5;
    }

    private static int sample(int[] values, int index) {
        return values[Math.clamp(index, 0, values.length - 1)];
    }

    // Hold both tops level while the upper shell is spawned or removed.
    int handoff(int from) {
        return from == 0 ? START + upLow.length - 1 + 3 : UNCOVER + downHigh.length - 1 + 3;
    }

    int duration(int from) {
        return from == 0 ? handoff(0) + 3 + upHigh.length - 1 + 6 : handoff(1) + downLow.length - 1 + 2;
    }

    int lower(int from, int elapsed) {
        return from == 0 ? sample(upLow, elapsed - START) : sample(downLow, elapsed - handoff(1));
    }

    int upper(int from, int elapsed) {
        return from == 0 ? sample(upHigh, elapsed - handoff(0) - 3) : sample(downHigh, elapsed - UNCOVER);
    }

    double surface(int from, int elapsed) {
        return Bay.BASE + height(lower(from, elapsed)) + height(upper(from, elapsed));
    }

    /** Whole blocks trail the physical platform up and retract before the platform can reach them. */
    int backing(int from, int elapsed) {
        int sample = elapsed + (from == 0 ? -8 : 4);
        return Math.max(Bay.BASE, (int) Math.floor(surface(from, sample) - .03));
    }
}
