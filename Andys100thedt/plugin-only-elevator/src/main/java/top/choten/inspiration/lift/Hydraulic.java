package top.choten.inspiration.lift;

import java.util.Objects;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.attribute.Attribute;
import org.bukkit.block.BlockFace;
import org.bukkit.entity.Item;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Shulker;
import org.bukkit.inventory.ItemStack;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.Vector;
import org.bukkit.util.BoundingBox;
import static top.choten.inspiration.lift.Bay.BASE;
import static top.choten.inspiration.lift.Bay.E;

/**
 * Two overlapping vanilla hitboxes. No references to riders. On hand-off both tops are exactly Y67.
 * Resting on a block while a freshly spawned shell opens avoids dropping through the unprimed shell.
 */
final class Hydraulic {
    private final Hall hall;
    private final int from;
    private final RamProfile profile;
    private Shulker lower, upper;
    private Item weight;
    private boolean parked, uncovered;
    private int backing;

    Hydraulic(Hall hall, int from, RamProfile profile) {
        this.hall = hall;
        this.from = from;
        this.profile = profile;
        backing = (int) E.feet(from);
    }

    static void park(Hall hall, int floor) {
        hall.fill(E.x - 1, BASE - 4, -1, E.x + 1, BASE - 2, 1, Material.POLISHED_TUFF);
        // Keep the pit capped, including during hand-off and retraction.
        hall.place(E, BASE);
        hall.fill(E.x - 1, BASE, -1, E.x + 1, BASE + 3, 1,
                floor == 1 ? Material.BARRIER : Material.AIR);
        if (floor == 1) hall.place(E, E.feet(1));
        else hall.erase(E, E.feet(1));
    }

    private Location at(double y) { return new Location(hall.world, E.center(), y, .5); }

    void prepare() {
        lower = spawn(BASE - 3, from == 0 ? 0 : 100);
        if (from == 1) upper = spawn(BASE, 50);
        double y = E.feet(from);
        // A loose, unmounted iron ingot is a visible independent test load. No Y corrections.
        weight = hall.world.dropItem(at(y + .01).add(-.91, 0, .81), ItemStack.of(Material.IRON_INGOT), i -> {
            i.addScoreboardTag(Scenery.TAG);
            i.setPersistent(false);
            i.setVelocity(new Vector());
            i.setCanPlayerPickup(false);
            i.setCanMobPickup(false);
            i.setPickupDelay(Integer.MAX_VALUE);
        });
        weight.setVelocity(new Vector());
    }

    private Shulker spawn(int y, int peek) {
        return hall.world.spawn(at(y), Shulker.class, s -> {
            s.addScoreboardTag(Scenery.TAG);
            s.setPersistent(false);
            s.setRemoveWhenFarAway(false);
            s.setAI(false);
            s.setInvulnerable(true);
            s.setSilent(true);
            s.setGravity(false);
            s.setAttachedFace(BlockFace.DOWN);
            s.addPotionEffect(new PotionEffect(PotionEffectType.INVISIBILITY, PotionEffect.INFINITE_DURATION,
                    0, false, false, false));
            Objects.requireNonNull(s.getAttribute(Attribute.SCALE)).setBaseValue(3.0);
            set(s, peek);
        });
    }

    private void set(Shulker shell, int percent) {
        if (shell.getAttachedFace() != BlockFace.DOWN) throw new IllegalStateException("Ram rotated");
        // Paper serializes (byte)(value * 100), so keep the input just above the truncation boundary.
        float target = percent == 100 ? 1f : (percent + .001f) / 100f;
        if (Math.round(shell.getPeek() * 100) != percent) shell.setPeek(target);
    }

    void tick(int t) {
        if (parked) return;
        if (!lower.isValid() || upper != null && !upper.isValid()) throw new IllegalStateException("Ram removed");
        if (!uncovered && t >= (from == 0 ? 3 : RamProfile.UNCOVER)) {
            if (Math.abs(movingTop() - E.feet(from)) > .01)
                throw new IllegalStateException("Support not at landing " + movingTop());
            if (from == 1) hall.erase(E, E.feet(1));
            uncovered = true;
        }
        if (from == 0 && t == profile.handoff(from)) {
            if (Math.abs(top() - 67) > .01) throw new IllegalStateException("Lower stage not extended");
            upper = spawn(BASE, 0);
        }
        if (from == 1 && t == profile.handoff(from)) {
            if (Math.abs(lower.getBoundingBox().getMaxY() - 67) > .01
                    || Math.abs(upper.getBoundingBox().getMaxY() - 67) > .01)
                throw new IllegalStateException("Stage mismatch");
            upper.remove();
            upper = null;
        }
        moveBacking(profile.backing(from, t));
        set(lower, profile.lower(from, t));
        if (upper != null) set(upper, profile.upper(from, t));
        if (t == profile.duration(from) + 5) {
            if (Math.abs(top() - E.feet(1 - from)) > .01) throw new IllegalStateException("Ram missed target");
            park(hall, 1 - from);
            backing = (int) E.feet(1 - from);
            parked = true;
            removeMechanism();
        }
    }

    /** The bellows conceals a solid, telescoping 3x3 plinth. It never lifts the load by placing a block
     * into it. Wait for the moving top, and also check the proposed volume independently of the rider log.
     */
    private void moveBacking(int target) {
        if (target > backing) {
            if (movingTop() < target + .01) return;
            var volume = new BoundingBox(E.x - 1, backing, -1, E.x + 2, target + .01, 2);
            if (!hall.world.getNearbyEntities(volume, e -> e != lower && e != upper
                    && (e instanceof LivingEntity || e instanceof Item)).isEmpty()) return;
            hall.fill(E.x - 1, backing, -1, E.x + 1, target - 1, 1, Material.BARRIER);
        } else if (target < backing) {
            hall.fill(E.x - 1, target, -1, E.x + 1, backing - 1, 1, Material.AIR);
        }
        backing = target;
    }

    int backing() { return backing; }
    double cargoY() { return weight == null || !weight.isValid() ? Double.NaN : weight.getY(); }
    double top() {
        if (parked) return E.feet(1 - from);
        return uncovered ? movingTop() : E.feet(from);
    }

    private double movingTop() {
        double bottom = lower.getBoundingBox().getMaxY();
        return upper == null ? bottom : Math.max(bottom, upper.getBoundingBox().getMaxY());
    }

    private void removeMechanism() {
        if (lower != null) lower.remove();
        if (upper != null) upper.remove();
    }

    void close() {
        if (!parked) {
            park(hall, from);
            removeMechanism();
        }
        if (weight != null) weight.remove();
    }
}
