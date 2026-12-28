package top.choten.inspiration.gantry;

/** Once requested, a trip waits for an uninterrupted clear interval, then rechecks behind closed gates. */
final class Interlock {
    static final int NOTICE = 24, VERIFY = 10;
    enum Phase { OPEN, WAIT, LOCK, MOVE, SETTLE }
    private Phase phase = Phase.OPEN;
    private boolean high;
    private int ticks;

    Phase phase() { return phase; }
    boolean high() { return high; }
    boolean doorsOpen() { return phase == Phase.OPEN || phase == Phase.WAIT; }

    boolean request(boolean destination) {
        if (phase != Phase.OPEN || destination == high) return false;
        phase = Phase.WAIT;
        ticks = 0;
        return true;
    }

    void sense(boolean occupied) {
        if (phase != Phase.WAIT && phase != Phase.LOCK) return;
        if (occupied) {
            phase = Phase.WAIT;
            ticks = 0;
        } else if (phase == Phase.WAIT && ++ticks >= NOTICE) {
            phase = Phase.LOCK;
            ticks = 0;
        } else if (phase == Phase.LOCK && ++ticks >= VERIFY) {
            phase = Phase.MOVE;
        }
    }

    void dock() {
        if (phase != Phase.MOVE) throw new IllegalStateException("Not moving");
        high = !high;
        phase = Phase.SETTLE;
        ticks = 0;
    }

    void settle() {
        if (phase == Phase.SETTLE && ++ticks >= 8) phase = Phase.OPEN;
    }
}
