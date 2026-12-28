package top.choten.inspiration.multi;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.BlockFace;
import org.bukkit.entity.Display;
import org.bukkit.entity.Item;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.entity.Shulker;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.BoundingBox;

/** Physical bearing surface only. Never receives a passenger list. */
final class CableDrive {
    private final World world;
    private final Map<Integer, List<Shulker>> rows = new HashMap<>();
    private int active;
    private double cap, measured, raw;

    CableDrive(World world) { this.world = world; }

    private void layer(int y, Material type) {
        for (int x = 70; x <= 72; x++) for (int z = 5; z <= 7; z++)
            world.getBlockAt(x, y, z).setType(type, false);
    }

    static int plate(double y) { return (int)Math.ceil(y) - 1; }

    void dock(double floor) {
        int y = plate(floor);
        if (y > 63) layer(y, floor % 1 == 0 ? Material.POLISHED_TUFF : Material.POLISHED_TUFF_SLAB);
        // Hand over the load before releasing the row, including a row sharing the new integer stop.
        for (int row : List.copyOf(rows.keySet())) retire(row, y);
        for (int row = 64; row <= 68; row++) if (row != y) layer(row, Material.AIR);
        active = 0;
        measured = raw = cap = floor;
    }

    private void activate(int y) {
        if (rows.containsKey(y)) return;
        if (y > 63) {
            var volume = new BoundingBox(70, y, 5, 73, y + 1 - 1e-6, 8);
            if (!world.getNearbyEntities(volume, e -> (e instanceof Item || e instanceof LivingEntity)
                    && !e.getScoreboardTags().contains(MultiStopLab.TAG)).isEmpty())
                throw new IllegalStateException("Occupied backing row " + y);
            layer(y, Material.BARRIER);
        }
        var grid = new ArrayList<Shulker>(9);
        rows.put(y, grid);
        for (int x = 70; x <= 72; x++) for (int z = 5; z <= 7; z++) {
            grid.add(world.spawn(new Location(world, x + .5, y, z + .5), Shulker.class, s -> {
                s.addScoreboardTag(MultiStopLab.TAG);
                s.setPersistent(false);
                s.setRemoveWhenFarAway(false);
                s.setAI(false);
                s.setGravity(false);
                s.setInvulnerable(true);
                s.setSilent(true);
                s.setLootTable(null);
                s.setAttachedFace(BlockFace.DOWN);
                s.addPotionEffect(new PotionEffect(PotionEffectType.INVISIBILITY, PotionEffect.INFINITE_DURATION,
                        0, false, false, false));
            }));
        }
    }

    private void retire(int y, int preserved) {
        for (var s : rows.remove(y)) s.remove();
        if (y > 63 && y != preserved) layer(y, Material.AIR);
    }

    private double top(int y) {
        var row = rows.get(y);
        double h = row.getFirst().getBoundingBox().getMaxY();
        int i = 0;
        for (var s : row) {
            int x = 70 + i / 3, z = 5 + i % 3;
            if (!s.isValid() || s.getAttachedFace() != BlockFace.DOWN ||
                    Math.abs(s.getX() - (x + .5)) > .001 || Math.abs(s.getZ() - (z + .5)) > .001 ||
                    Math.abs(s.getY() - y) > .001 || Math.abs(s.getBoundingBox().getMaxY() - h) > .001 ||
                    (y > 63 && world.getBlockAt(x, y, z).getType() != Material.BARRIER))
                throw new IllegalStateException("Invalid support at " + y + "/" + i + " face=" + s.getAttachedFace());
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
        raw = top(base);
        if (active != 0 && active != base && Math.abs(top(active) - raw) > .001)
            throw new IllegalStateException("Unlevel exchange at " + base + ": " + top(active) + " vs " + raw);
        active = base;
        for (int y : List.copyOf(rows.keySet())) if (y != active && y != frame.reserve()) retire(y, -1);
        if (frame.reserve() != 0) {
            activate(frame.reserve());
            top(frame.reserve());
            open(frame.reserve(), 100);
        }
        if (cap != 0 && frame.cap() == 0) {
            if (Math.abs(raw - cap) > .001) throw new IllegalStateException("Not level with " + cap + ": " + raw);
            // Clearing the other stops here would erase the pre-opened receiver one block below.
            int y = plate(cap);
            if (y > 63 && !rows.containsKey(y)) layer(y, Material.AIR);
            cap = 0;
        }
        measured = cap == 0 ? raw : cap;
        if (Math.abs(measured - frame.deck()) > .065) throw new IllegalStateException("Off schedule " + measured);
        open(active, frame.percent());
    }

    boolean touchesOnlySurface(Player player, Location target) {
        if (active == 0 || cap != 0 || player.isInsideVehicle() || player.getWorld() != world) return false;
        var body = player.getBoundingBox();
        if (Math.abs(body.getWidthX() - .6) > 1e-5 || Math.abs(body.getWidthZ() - .6) > 1e-5
                || body.getHeight() < 1.49 || body.getHeight() > 1.81) return false;
        double x = target.getX(), y = target.getY(), z = target.getZ();
        if (y < active + 1 - 1e-6) return false;
        var box = new BoundingBox(x - .299999, y, z - .299999, x + .299999, y + body.getHeight(), z + .299999);
        for (int i = (int)box.getMinX(); i <= box.getMaxX(); i++)
            for (int j = (int)box.getMinY(); j <= box.getMaxY(); j++)
                for (int k = (int)box.getMinZ(); k <= box.getMaxZ(); k++)
                    if (!world.getBlockAt(i, j, k).getType().isAir()) return false;
        boolean touching = false;
        var current = rows.get(active);
        for (var e : world.getNearbyEntities(box)) {
            if (e == player || e instanceof Display) continue;
            if (!(e instanceof Shulker s) || !current.contains(s) || !s.isValid()
                    || s.getAttachedFace() != BlockFace.DOWN || Math.abs(s.getBoundingBox().getMaxY() - raw) > .065)
                return false;
            touching = true;
        }
        return touching;
    }

    boolean clearBelow() { return rows.keySet().stream().allMatch(y -> y >= 66); }
    double surface() { return measured; }
    double raw() { return raw; }
    int count() { return rows.size() * 9; }
}
