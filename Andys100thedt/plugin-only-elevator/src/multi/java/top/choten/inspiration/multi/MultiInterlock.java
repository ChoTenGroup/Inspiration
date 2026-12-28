package top.choten.inspiration.multi;

import java.util.ArrayDeque;
import java.util.List;

/** Three calls fit in one car and a two-entry queue. Only turn aside while both paths agree. */
final class MultiInterlock {
    static final int NOTICE = 24, VERIFY = 10, SETTLE = 8, DWELL = 116;
    enum Phase { OPEN, WAIT, LOCK, MOVE, LEVEL, FAULT }
    enum Reply { ACCEPTED, INSERTED, QUEUED, ALREADY, HERE, REOPENED, INVALID, FAULT }

    private final Sequence plan;
    private final ArrayDeque<Integer> queue = new ArrayDeque<>();
    private Phase phase = Phase.OPEN;
    private int floor, destination = -1;
    private int remaining, tick;
    private List<Sequence.Frame> path = List.of();

    MultiInterlock(Sequence plan) { this.plan = plan; }
    Phase phase() { return phase; }
    int floor() { return floor; }
    int destination() { return destination; }
    List<Integer> queued() { return List.copyOf(queue); }
    int elapsed() { return tick; }
    int remaining() { return remaining; }
    boolean doorsOpen() { return phase == Phase.OPEN || phase == Phase.WAIT; }
    boolean canInsert() {
        return Math.abs(floor - destination) == 2 && (phase == Phase.WAIT || phase == Phase.LOCK
                || phase == Phase.MOVE && tick <= plan.deadline(floor));
    }

    Reply request(int target) {
        if (target < 0 || target > 2) return Reply.INVALID;
        if (phase == Phase.FAULT) return Reply.FAULT;
        if (target == floor && phase != Phase.MOVE) {
            if (phase == Phase.LOCK || phase == Phase.WAIT) {
                boolean reopen = phase == Phase.LOCK;
                phase = Phase.WAIT;
                remaining = DWELL + NOTICE;
                return reopen ? Reply.REOPENED : Reply.HERE;
            }
            return Reply.HERE;
        }
        if (target == destination || queue.contains(target)) return Reply.ALREADY;
        if (phase == Phase.OPEN) {
            start(target, NOTICE);
            return Reply.ACCEPTED;
        }
        if (target == 1 && canInsert()) {
            queue.addFirst(destination);
            destination = 1;
            if (phase == Phase.MOVE) path = plan.route(floor, 1);
            return Reply.INSERTED;
        }
        queue.addLast(target);
        return Reply.QUEUED;
    }

    private void start(int target, int wait) {
        phase = Phase.WAIT;
        destination = target;
        remaining = wait;
    }

    void sense(boolean occupied) {
        if (phase != Phase.WAIT && phase != Phase.LOCK) throw new IllegalStateException("Not closing");
        if (occupied) {
            phase = Phase.WAIT;
            remaining = Math.max(NOTICE, remaining - 1);
        } else if (--remaining == 0) {
            if (phase == Phase.WAIT) {
                phase = Phase.LOCK;
                remaining = VERIFY;
            } else {
                phase = Phase.MOVE;
                path = plan.route(floor, destination);
                tick = 0;
            }
        }
    }

    Sequence.Frame frame() {
        if (phase != Phase.MOVE) throw new IllegalStateException("Not moving");
        return path.get(tick);
    }

    void advance() {
        if (phase != Phase.MOVE) throw new IllegalStateException("Not moving");
        if (++tick == path.size()) {
            phase = Phase.LEVEL;
            floor = destination;
            destination = -1;
            remaining = SETTLE;
        }
    }

    void settle() {
        if (phase != Phase.LEVEL) throw new IllegalStateException("Not levelling");
        tick++;
        if (--remaining > 0) return;
        if (queue.isEmpty()) phase = Phase.OPEN;
        else start(queue.removeFirst(), DWELL + NOTICE);
    }

    void stop() {
        phase = Phase.FAULT;
        remaining = 0;
        destination = -1;
        queue.clear();
    }
}
