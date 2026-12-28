package top.choten.inspiration.gantry;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.BlockFace;
import org.bukkit.entity.Item;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Shulker;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.BoundingBox;

/** Activates a 3x3 row, checks its measured collision surface, then retires the previous row. */
final class CableDrive {
    private final World world;
    private final Map<Integer, List<Shulker>> rows = new HashMap<>();
    private boolean covered;
    private int active;
    private double measured;

    CableDrive(World world) {
        this.world = world;
    }

    private void layer(int y, Material type) {
        for (int x = 54; x <= 56; x++) for (int z = 5; z <= 7; z++)
            world.getBlockAt(x, y, z).setType(type, false);
    }

    void dock(boolean high) {
        // Real bottom slabs bear weight at the top. The floor under the hoist never moves.
        layer(68, high ? Material.POLISHED_TUFF_SLAB : Material.AIR);
        for (int y : List.copyOf(rows.keySet())) retire(y);
        for (int y = 64; y < 68; y++) layer(y, Material.AIR);
        covered = high;
        active = 0;
        measured = high ? 68.5 : 64;
    }

    private void activate(int y) {
        if (rows.containsKey(y)) return;
        // A thin travelling backing row, never a column. Never use these blocks to lift a passenger.
        if (y > 63) {
            var volume = new BoundingBox(54, y, 5, 57, y + 1 - 1e-6, 8);
            if (!world.getNearbyEntities(volume, e -> e instanceof Item ||
                    (e instanceof LivingEntity && !e.getScoreboardTags().contains(GantryLab.TAG))).isEmpty())
                throw new IllegalStateException("Occupied backing row " + y);
            layer(y, Material.BARRIER);
        }
        var grid = new ArrayList<Shulker>(9);
        rows.put(y, grid);
        for (int x = 54; x <= 56; x++) for (int z = 5; z <= 7; z++) {
            grid.add(world.spawn(new Location(world, x + .5, y, z + .5), Shulker.class, s -> {
                s.addScoreboardTag(GantryLab.TAG);
                s.setPersistent(false);
                s.setRemoveWhenFarAway(false);
                s.setAI(false);
                s.setGravity(false);
                s.setInvulnerable(true);
                s.setSilent(true);
                s.setAttachedFace(BlockFace.DOWN);
                s.addPotionEffect(new PotionEffect(PotionEffectType.INVISIBILITY, PotionEffect.INFINITE_DURATION,
                        0, false, false, false));
            }));
        }
    }

    private void retire(int y) {
        for (var s : rows.remove(y)) s.remove();
        if (y > 63) layer(y, Material.AIR);
    }

    private double top(int y) {
        var row = rows.get(y);
        double h = row.getFirst().getBoundingBox().getMaxY();
        int i = 0;
        for (var s : row) {
            if (!s.isValid() || s.getAttachedFace() != BlockFace.DOWN ||
                    Math.abs(s.getX() - (54.5 + i / 3)) > .001 || Math.abs(s.getZ() - (5.5 + i % 3)) > .001 ||
                    Math.abs(s.getY() - y) > .001 || Math.abs(s.getBoundingBox().getMaxY() - h) > .001)
                throw new IllegalStateException("Missing, turned or uneven support at " + y + "/" + i);
            i++;
        }
        return h;
    }

    private void open(int y, int percent) {
        float target = percent == 100 ? 1f : (percent + .001f) / 100f;
        for (var s : rows.get(y)) if (Math.round(s.getPeek() * 100) != percent) s.setPeek(target);
    }

    void advance(Sequence.Frame frame) {
        int base = frame.base();
        activate(base);
        double h = top(base);
        if (active != 0 && active != base && Math.abs(top(active) - h) > .001)
            throw new IllegalStateException("Unlevel exchange at " + base + ": " + top(active) + " vs " + h);
        active = base;
        for (int y : List.copyOf(rows.keySet())) if (y != active && y != frame.reserve()) retire(y);
        if (frame.reserve() != 0) {
            activate(frame.reserve());
            top(frame.reserve());
            open(frame.reserve(), 100);
        }
        if (covered && !frame.covered()) {
            if (Math.abs(h - 68.5) > .001) throw new IllegalStateException("Missing top support");
            layer(68, Material.AIR);
            covered = false;
        }
        measured = covered ? 68.5 : h;
        if (Math.abs(measured - frame.deck()) > .065) throw new IllegalStateException("Off schedule " + measured);
        open(active, frame.percent());
    }

    boolean clearBelow() {
        return rows.keySet().stream().allMatch(y -> y >= 66);
    }

    double surface() { return measured; }
    int count() { return rows.size() * 9; }
}
