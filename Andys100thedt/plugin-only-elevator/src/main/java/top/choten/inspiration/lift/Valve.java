package top.choten.inspiration.lift;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Location;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.TextDisplay;
import org.joml.Matrix4f;
import static org.bukkit.Material.*;

/** The upper gallery has a reason to exist. A manual supply valve is in series with E's breaker. */
final class Valve {
    private final ItemDisplay wheel;
    private final TextDisplay plate;
    private boolean open;

    Valve(Hall h, boolean open) {
        // Two blocks through a brick wall, then a small service room beyond the public gallery.
        h.fill(32, 67, 1, 40, 73, 7, BRICKS);
        h.fill(31, 68, 3, 33, 71, 5, AIR);
        h.fill(33, 68, 2, 39, 72, 6, AIR);
        for (int x = 31; x <= 39; x++) {
            int span = x < 33 ? 1 : 2;
            for (int z = 4 - span; z <= 4 + span; z++)
                h.slab(x, 68.5, z, POLISHED_TUFF_SLAB);
        }
        h.fill(33, 69, 1, 39, 69, 1, TUFF_BRICKS);
        h.fill(33, 69, 7, 39, 69, 7, TUFF_BRICKS);
        h.fill(31, 72, 3, 32, 72, 5, POLISHED_TUFF);
        h.fill(33, 72, 6, 39, 72, 6, WAXED_WEATHERED_COPPER);
        h.fill(38, 69, 4, 38, 73, 4, WAXED_WEATHERED_COPPER);
        h.fill(38, 72, 4, 38, 72, 6, WAXED_WEATHERED_COPPER);
        h.put(38, 70, 4, WAXED_EXPOSED_COPPER);
        h.put(38, 69, 5, LIGHT);
        h.put(33, 70, 4, LIGHT);
        h.lamp(35, 72, 4);
        h.art.label(30.98, 72.28, 4.5, 90, 1.25, "E   /   供油阀", Hall.AMBER);
        h.art.label(32.02, 72.28, 4.5, -90, 1.02, "检修桥", Hall.IVORY);
        for (double y : new double[]{69.55, 71.45}) {
            h.art.box(POLISHED_TUFF, null, 38.5, y, 4.5, 1.13, .22, 1.13);
            h.art.box(WAXED_EXPOSED_COPPER, null, 38.5, y + .12, 4.5, 1.16, .06, 1.16);
        }
        h.art.box(IRON_BLOCK, null, 37.86, 70.5, 4.5, .45, .2, .2);
        h.art.box(GRAY_CONCRETE, null, 37.86, 71.77, 4.5, .13, .52, 3.15);
        wheel = h.art.box(RED_CONCRETE, "wheel", 37.72, 70.5, 4.5, .24, 1.32, 1.32);
        wheel.setInterpolationDuration(10);
        plate = h.art.label(37.78, 71.64, 4.5, 90, 1.1, "", Hall.GREEN);
        set(open);
    }

    static Location visit(Hall h) { return new Location(h.world, 34.5, 68.5, 4.5, -90, -6); }
    static boolean hit(int x, int y, int z) { return x == 38 && y == 70 && z == 4; }
    boolean open() { return open; }

    void set(boolean on) {
        open = on;
        wheel.setTransformationMatrix(new Matrix4f().rotateX(on ? 0f : (float) (Math.PI / 4))
                .scale(.24f, 1.32f, 1.32f));
        wheel.setInterpolationDelay(0);
        plate.text(Component.text(on ? "E   /   供油" : "E   /   隔离", TextColor.color(on ? Hall.GREEN : Hall.AMBER)));
    }
}
