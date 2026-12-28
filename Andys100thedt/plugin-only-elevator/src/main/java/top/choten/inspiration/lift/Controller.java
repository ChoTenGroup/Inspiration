package top.choten.inspiration.lift;

/**
 * Two stops. Only the interlock knows when a trip may begin.
 * floor = last locked floor until arrival. One outstanding return call is enough for two stops.
 */
final class Controller {
    enum Phase { OPEN, CLOSING, RUN, DOCKING, OPENING }
    enum Reply { ACCEPTED, HERE, ALREADY, QUEUED, NO_POWER, REOPENING }

    static final int DOOR = 16;
    static final int WARNING = 12;
    static final int DWELL = 60;
    static final int TRAVEL = 72;
    static final int SETTLE = 12;

    private Phase phase = Phase.OPEN;
    private final Bay bay;
    private RamProfile profile = RamProfile.NORMAL;
    private int travel;
    private int floor;
    private boolean power, call, recall;
    private int aperture = DOOR;
    private int elapsed, hold;

    Controller(Bay bay, int floor, boolean power) {
        if (floor != 0 && floor != 1) throw new IllegalArgumentException("floor");
        this.bay = bay;
        this.floor = floor;
        this.power = power;
    }

    Phase phase() { return phase; }
    int floor() { return floor; }
    boolean powered() { return power; }
    boolean pending() { return call || recall; }
    int elapsed() { return elapsed; }
    int aperture() { return aperture; }
    RamProfile profile() { return profile; }

    boolean speed(RamProfile requested) {
        if (bay != Bay.E || phase != Phase.OPEN || pending()) return false;
        profile = requested;
        return true;
    }

    Reply request(int target) {
        if (target != 0 && target != 1) throw new IllegalArgumentException("target");
        if (!power) return Reply.NO_POWER;
        if (phase == Phase.RUN) {
            if (target != floor || recall) return Reply.ALREADY;
            recall = true;
            return Reply.QUEUED;
        }
        if (target == floor) {
            if (phase == Phase.CLOSING) {
                reopen();
                return Reply.REOPENING;
            }
            if (call) hold = DWELL;
            return Reply.HERE;
        }
        if (call || phase == Phase.CLOSING) return Reply.ALREADY;
        call = true;
        hold = Math.max(hold, WARNING);
        return phase == Phase.OPEN ? Reply.ACCEPTED : Reply.QUEUED;
    }

    /** Loss of mains before departure reopens. A committed trip brakes at its destination. */
    void power(boolean on) {
        power = on;
        if (!on) {
            call = recall = false;
            hold = 0;
            if (phase == Phase.CLOSING) reopen();
        }
    }

    private void reopen() {
        call = false;
        hold = 0;
        phase = Phase.OPENING;
    }

    /** Blocked includes a body across the threshold and a passenger not ready to board. */
    void tick(boolean blocked) {
        switch (phase) {
            case OPEN -> {
                if (hold > 0) hold--;
                if (blocked && call) hold = Math.max(hold, WARNING);
                if (power && call && hold == 0) phase = Phase.CLOSING;
            }
            case CLOSING -> {
                if (blocked) reopen();
                else if (--aperture == 0) {
                    phase = Phase.RUN;
                    travel = bay == Bay.E ? profile.duration(floor) : TRAVEL;
                    call = false;
                    elapsed = 0;
                }
            }
            case RUN -> {
                if (++elapsed == travel) {
                    floor = 1 - floor;
                    call = recall;
                    recall = false;
                    hold = call ? DWELL : 0;
                    phase = Phase.DOCKING;
                }
            }
            case DOCKING -> {
                if (++elapsed == travel + SETTLE) phase = Phase.OPENING;
            }
            case OPENING -> {
                if (++aperture >= DOOR) {
                    aperture = DOOR;
                    phase = Phase.OPEN;
                    elapsed = 0;
                    if (call) hold = DWELL;
                }
            }
        }
    }

    void reset(int at, boolean on) {
        floor = at;
        profile = RamProfile.NORMAL;
        power = on;
        call = recall = false;
        aperture = DOOR;
        hold = elapsed = 0;
        phase = Phase.OPEN;
    }
}
