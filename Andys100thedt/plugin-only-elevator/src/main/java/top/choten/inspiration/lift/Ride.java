package top.choten.inspiration.lift;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.entity.BlockDisplay;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import static top.choten.inspiration.lift.Controller.TRAVEL;

/** A committed trip. Physics strategies share the doors, dispatch, rider census and recorder. */
final class Ride {
    private static final NamespacedKey WEIGHT = new NamespacedKey("liftlab", "weight");
    private static final NamespacedKey FALL = new NamespacedKey("liftlab", "landing");
    private static final NamespacedKey START = new NamespacedKey("liftlab", "jump");
    // On a zero-height Display, the 26.2 player attachment is 0.6 m above its feet.
    private static final double SEAT = .60;
    private final LiftLab plugin;
    private final Bay bay;
    private final Hall hall;
    private final int from;
    private final double start, end;
    private final Map<UUID, Rider> riders = new LinkedHashMap<>();
    private final Trace trace;
    private final PlatformView platform;
    private final RamProfile profile;
    private Hydraulic ram;
    private double surface;
    private boolean landed;

    Ride(LiftLab plugin, Hall hall, Bay bay, int from, List<Player> people, PlatformView platform, RamProfile profile) {
        this.plugin = plugin;
        this.hall = hall;
        this.bay = bay;
        this.from = from;
        this.start = surface = bay.feet(from);
        this.end = bay.feet(1 - from);
        this.profile = profile;
        this.trace = new Trace(plugin, bay, from, profile);
        this.platform = platform;
        if (bay == Bay.B) hall.erase(bay, start);
        for (Player p : people) riders.put(p.getUniqueId(), new Rider(p));
    }

    void board() {
        plugin.getLogger().info("DEPART " + trace.id + " people=" + riders.size()
                + (bay == Bay.E ? " speed=" + profile : ""));
        if (bay == Bay.E) {
            ram = new Hydraulic(hall, from, profile);
            ram.prepare();
        }
        for (Rider rider : riders.values()) rider.board();
        record(0);
    }

    static double gravity(Player p) { return attr(p, Attribute.GRAVITY).getValue(); }
    static AttributeInstance attr(Player p, Attribute key) { return Objects.requireNonNull(p.getAttribute(key)); }

    static boolean modified(Player p) {
        return attr(p, Attribute.GRAVITY).getModifier(WEIGHT) != null
                || attr(p, Attribute.SAFE_FALL_DISTANCE).getModifier(FALL) != null
                || attr(p, Attribute.JUMP_STRENGTH).getModifier(START) != null;
    }

    static void releaseModifiers(Player p) {
        attr(p, Attribute.GRAVITY).removeModifier(WEIGHT);
        attr(p, Attribute.SAFE_FALL_DISTANCE).removeModifier(FALL);
        attr(p, Attribute.JUMP_STRENGTH).removeModifier(START);
    }

    private final class Rider {
        final Player player;
        final Location initial;
        BlockDisplay seat;
        int transfers, impulses;

        Rider(Player p) {
            player = p;
            initial = p.getLocation();
        }

        void board() {
            Player p = player;
            if (bay == Bay.B) {
                // An empty Display is a vehicle with no AI, inventory, hitbox or visible geometry.
                seat = hall.world.spawn(initial.clone().add(0, SEAT, 0), BlockDisplay.class, s -> {
                    s.setBlock(Material.AIR.createBlockData());
                    s.setGravity(false);
                    s.setPersistent(false);
                    s.setInvulnerable(true);
                    s.setTeleportDuration(1);
                    s.addScoreboardTag(Scenery.TAG);
                });
                if (!seat.addPassenger(p)) throw new IllegalStateException("Failed to mount " + p.getName());
            } else if (bay == Bay.D) {
                double speed = (end - start) / Kinematics.GLIDE;
                var weight = attr(p, Attribute.GRAVITY);
                weight.addTransientModifier(new AttributeModifier(WEIGHT,
                        Kinematics.gravityFor(speed) - weight.getValue(), AttributeModifier.Operation.ADD_NUMBER));
                attr(p, Attribute.SAFE_FALL_DISTANCE).addTransientModifier(new AttributeModifier(
                        FALL, bay.rise + 1, AttributeModifier.Operation.ADD_NUMBER));
                // Allow attributes to reach the client before the first motion packet.
                attr(p, Attribute.JUMP_STRENGTH).addTransientModifier(new AttributeModifier(
                        START, -1, AttributeModifier.Operation.MULTIPLY_SCALAR_1));
            }
        }

        void push(double vy) {
            player.setVelocity(player.getVelocity().setY(vy));
            impulses++;
        }

        void at(double y) {
            Location to = player.getLocation();
            to.setY(y);
            transfer(to);
        }

        void transfer(Location to) {
            if (!player.teleport(to)) throw new IllegalStateException("Move cancelled for " + player.getName());
            player.setFallDistance(0);
            transfers++;
        }

        void unseat() {
            if (seat == null) return;
            var old = seat;
            seat = null; // permit this specific dismount
            old.removePassenger(player);
            old.remove();
        }

        void release() {
            unseat();
            if (bay == Bay.D) {
                player.setFallDistance(0);
                releaseModifiers(player);
            }
        }
    }

    void tick(int t) {
        double previous = surface;
        surface = Kinematics.surface(bay, from, t, profile);
        platform.move(surface);
        switch (bay) {
            case A -> {
                if (t == TRAVEL / 2) {
                    for (var r : riders.values()) r.transfer(r.player.getLocation().add(0, end - start, 0));
                }
            }
            case B -> {
                if (!landed) {
                    for (var r : riders.values()) {
                        Location pos = r.initial.clone();
                        pos.setY(surface + SEAT);
                        if (r.seat == null || !r.seat.isValid() || !r.seat.getPassengers().contains(r.player)
                                || !r.seat.teleport(pos)) throw new IllegalStateException("Lost seat");
                    }
                    if (t == TRAVEL + 2) {
                        dock();
                        for (var r : riders.values()) {
                            r.unseat();
                            Location pos = r.player.getLocation();
                            pos.set(r.initial.getX(), end, r.initial.getZ());
                            r.transfer(pos);
                        }
                    }
                }
            }
            case C -> {
                if (from == 0 && t <= TRAVEL && t % Kinematics.STEP == 1) {
                    for (var r : riders.values()) {
                        // A late movement report can still show the previous kick's 0.20 m overshoot.
                        if (r.player.getY() < surface + .24) r.push(Kinematics.KICK);
                    }
                }
                if (previous != surface) {
                    // Never place the next solid slab through a player's feet.
                    if (from == 0) for (var r : riders.values()) {
                        if (r.player.getY() < surface - .001) r.at(surface);
                    }
                    hall.erase(bay, previous);
                    hall.place(bay, surface);
                }
            }
            case D -> {
                if (t == Kinematics.WARMUP) {
                    hall.erase(bay, start);
                    for (var r : riders.values()) r.push((end - start) / Kinematics.GLIDE);
                }
                if (from == 1 && t == TRAVEL - 12) hall.place(bay, end);
                if (!landed && t >= TRAVEL) {
                    // A client can be a tick or two behind. Leave space for it to clear the top.
                    boolean clear = riders.values().stream().allMatch(r -> r.player.getY() >= end - .001);
                    if (clear || t >= TRAVEL + 5) {
                        for (var r : riders.values()) {
                            if (r.player.getY() < end - .001 || r.player.getY() > end + .6) r.at(end);
                            attr(r.player, Attribute.GRAVITY).removeModifier(WEIGHT);
                        }
                        dock();
                    }
                }
            }
            case E -> ram.tick(t);
        }
        record(t);
    }

    private void dock() {
        hall.place(bay, end);
        landed = true;
    }

    private void record(int t) {
        for (Rider r : riders.values()) trace.sample(r.player, t, surface, r.transfers, r.impulses, ram);
    }

    boolean riding(Player p) { return riders.containsKey(p.getUniqueId()); }

    boolean isSeat(Player p, Entity e) {
        Rider r = riders.get(p.getUniqueId());
        return r != null && e.equals(r.seat);
    }

    void detach(Player p) {
        var rider = riders.remove(p.getUniqueId());
        if (rider != null) rider.release();
    }

    void finish(boolean normal) {
        if (ram != null) ram.close();
        for (var r : List.copyOf(riders.values())) {
            r.release();
            if (!normal && r.player.isOnline() && !r.player.isDead()) r.player.teleport(hall.visit(bay, from));
        }
        riders.clear();
        trace.finish(normal ? "complete" : "aborted");
    }
}
