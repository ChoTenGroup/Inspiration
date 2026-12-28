package top.choten.inspiration.multi;

import java.util.ArrayList;
import java.util.List;

/** Each stop is independent of the previous journey. Heights are multiples of half a block. */
final class Sequence {
    static final int FULL = 32, PREPARE = 24, REST = 7;
    private final double[] stops;
    private final List<List<Frame>> trips = new ArrayList<>(9);
    private final int[] lastCall = new int[3];

    record Frame(int base, int percent, int reserve, double cap) {
        double support() { return base + 1 + .5 * (1 - Math.cos(Math.PI * percent / 100)); }
        double deck() { return cap == 0 ? support() : cap; }
    }

    Sequence(double middle) { this(middle, false); }

    Sequence(double middle, boolean pulse) {
        if (middle != 66 && middle != 66.5) throw new IllegalArgumentException("Use middle floor 66 or 66.5");
        stops = new double[]{64, middle, 68.5};
        for (double a : stops) for (double b : stops)
            trips.add(a == b ? List.of() : ramp(a, b, pulse));
        for (int start : new int[]{0, 2}) {
            var direct = route(start, 2 - start);
            var shortTrip = route(start, 1);
            int n = 0;
            // A diversion may reuse only identical active, reserve and cover rows. Leave a braking margin.
            while (n < shortTrip.size() && shortTrip.get(n).equals(direct.get(n))
                    && Math.abs(direct.get(n).deck() - middle) > .00001) n++;
            lastCall[start] = n - 8;
        }
    }

    double y(int stop) { return stops[stop]; }
    int deadline(int from) { return lastCall[from]; }

    List<Frame> route(int from, int to) {
        if (from == to || from < 0 || from > 2 || to < 0 || to > 2)
            throw new IllegalArgumentException("Journey requires distinct stops 0, 1 or 2");
        return trips.get(3 * from + to);
    }

    private static List<Frame> ramp(double from, double to, boolean pulse) {
        var frames = new ArrayList<Frame>();
        boolean up = to > from;
        // In the optional profile each push is followed by three ticks of rest, so a
        // vanilla player has time to regain ground. Keep the descending schedule intact.
        int full = up && pulse ? 26 : FULL;
        int interval = up && pulse ? 4 : 1;
        // Each row y covers [y+1, y+2]. At an integer start choose the row on the travelling side.
        int first = up ? (int)from - 1 : (int)Math.ceil(from) - 2;
        int last = up ? (int)Math.ceil(to) - 2 : (int)to - 1;
        for (int row = first; ; row += up ? 1 : -1) {
            int begin = row == first ? (int)((from - row - 1) * full) : up ? 0 : full;
            int end = row == last ? (int)((to - row - 1) * full) : up ? full : 0;
            int steps = Math.abs(end - begin) * interval;
            int reserve = !up && row != last ? row - 1 : 0;
            int warm = row != first ? 1 : begin == 0 ? 4 : PREPARE;
            int hold = REST + (row == last ? 20 : 0);
            for (int t = -warm; t <= steps + hold; t++) {
                int pos = begin + (up ? 1 : -1) * (Math.clamp(t, 0, steps) / interval);
                int percent = Math.round(100f * pos / full);
                // Give the client a stable 4% before closing to 0. Avoid a persistent 1% residual.
                if (!up && row == last && end == 0 && t >= steps - 1 && t < steps + 5) percent = 4;
                frames.add(new Frame(row, percent, reserve, row == first && t < 0 ? from : 0));
            }
            if (row == last) return List.copyOf(frames);
        }
    }
}
