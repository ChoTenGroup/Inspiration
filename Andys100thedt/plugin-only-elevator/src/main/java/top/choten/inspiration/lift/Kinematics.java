package top.choten.inspiration.lift;

/** Distances in blocks, times in server ticks. */
final class Kinematics {
    static final int STEP = 8;
    static final double DRAG = 0.98F;
    static final double KICK = 0.30;
    static final int LIFT_AT = 6;
    static final int WARMUP = 8;
    static final int GLIDE = Controller.TRAVEL - WARMUP;

    static double gravityFor(double v) {
        // Vanilla air integration: vNext = (v - g) * 0.98F.
        return v - v / DRAG;
    }

    static double smooth(double t) {
        t = Math.clamp(t, 0, 1);
        return t * t * (3 - 2 * t);
    }

    static double surface(Bay bay, int from, int elapsed, RamProfile profile) {
        double t = Math.clamp(elapsed / (double) Controller.TRAVEL, 0, 1);
        double start = bay.feet(from);
        double delta = bay.feet(1 - from) - start;
        return switch (bay) {
            case A -> t < .5 ? start : start + delta;
            case B -> start + delta * smooth(t);
            case C -> {
                int offset = from == 0 ? LIFT_AT : 1;
                int half = Math.clamp((elapsed + STEP - offset) / STEP, 0, (int) (bay.rise * 2));
                yield start + half * (from == 0 ? .5 : -.5);
            }
            case D -> start + delta * Math.clamp((elapsed - WARMUP) / (double) GLIDE, 0, 1);
            case E -> profile.surface(from, elapsed);
        };
    }

    private Kinematics() {}
}
