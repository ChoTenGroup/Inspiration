package top.choten.inspiration.multi;

/** Small history of the actual ascending surface. No player state or predicted velocity. */
final class DeckContact {
    private static final int WINDOW = 10;
    private static final double EPS = .00008;
    private final double[] heights = new double[WINDOW];
    private int count;

    void reset() { count = 0; }
    void sample(double y) { heights[count++ % WINDOW] = y; }
    double oldest() { return count == 0 ? Double.NaN : heights[Math.max(0, count - WINDOW) % WINDOW]; }
    double latest() { return count == 0 ? Double.NaN : heights[(count - 1) % WINDOW]; }

    static boolean inside(double x, double z) {
        // Normal 0.6-wide player, including float rounding at the four walls.
        return x >= 70.299999 && x <= 72.700001 && z >= 5.299999 && z <= 7.700001;
    }

    static boolean reachable(double feet) {
        // A client receiving two updates in one tick can pass through an intermediate peek.
        // In 26.2 the shulker advances by 5 percentage points towards an integer target.
        if (!Double.isFinite(feet)) return false;
        double pastBlock = feet - Math.floor(feet);
        long percent = Math.round(100 * Math.acos(1 - 2 * pastBlock) / Math.PI);
        return Math.abs(pastBlock - .5 * (1 - Math.cos(Math.PI * percent / 100))) < EPS;
    }

    boolean fits(double x, double y, double z, double nextX, double nextY, double nextZ) {
        if (count == 0 || !inside(x, z) || !inside(nextX, nextZ)) return false;
        double top = latest();
        return Math.hypot(x - nextX, z - nextZ) <= .32 && Math.abs(y - nextY) <= .18
                && y >= top - .45 && y <= top + .20
                && nextY >= Math.max(oldest() - EPS, top - .42) && nextY <= top + EPS && reachable(nextY);
    }
}
