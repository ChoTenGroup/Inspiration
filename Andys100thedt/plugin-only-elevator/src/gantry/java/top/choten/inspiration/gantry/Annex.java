package top.choten.inspiration.gantry;

import java.util.ArrayList;
import java.util.List;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.BlockFace;
import org.bukkit.block.data.Directional;
import org.bukkit.block.data.FaceAttachable;
import org.bukkit.block.data.type.Switch;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Item;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.TextDisplay;
import org.bukkit.inventory.ItemStack;
import org.bukkit.util.BoundingBox;
import org.joml.Matrix4f;
import static org.bukkit.Material.*;

/** A 15x13 test room in one chunk. Passage runs west to east, the landings face south. */
final class Annex {
    private static final int CREAM = 0xffedd3, GREEN = 0x7affe0, GOLD = 0xffc15b, RED = 0xff8868;
    private static final Material GRATE = WAXED_EXPOSED_COPPER_GRATE;
    private final World world;
    private final List<Display> displays = new ArrayList<>();
    private final List<ItemDisplay> ropes = new ArrayList<>();
    private final List<TextDisplay> side = new ArrayList<>(), front = new ArrayList<>();
    private ItemDisplay deck;
    private boolean cross;
    private int landing = -1;
    private double lastY = Double.NaN;

    Annex(World world) { this.world = world; }

    private void fill(int x, int y, int z, int endX, int endY, int endZ, Material type) {
        for (int i = x; i <= endX; i++) for (int j = y; j <= endY; j++)
            for (int k = z; k <= endZ; k++) {
                var block = world.getBlockAt(i, j, k);
                if (block.getType() != type) block.setType(type, false);
            }
    }

    private <D extends Display> D art(Class<D> type, double x, double y, double z, float yaw) {
        D d = world.spawn(new Location(world, x, y, z, yaw, 0), type, e -> {
            e.addScoreboardTag(GantryLab.TAG);
            e.setPersistent(false);
            e.setInvulnerable(true);
            e.setGravity(false);
            e.setTeleportDuration(1);
        });
        displays.add(d);
        return d;
    }

    private static void size(Display d, double x, double y, double z) {
        d.setTransformationMatrix(new Matrix4f().scaling((float)x, (float)y, (float)z));
    }

    private ItemDisplay box(Material block, String skin, double x, double y, double z,
                            double dx, double dy, double dz) {
        ItemDisplay d = art(ItemDisplay.class, x, y, z, 0);
        var item = ItemStack.of(block);
        if (skin != null) {
            item.editMeta(m -> {
                var data = m.getCustomModelDataComponent();
                data.setStrings(List.of("lift:" + skin));
                m.setCustomModelDataComponent(data);
            });
            d.setBrightness(new Display.Brightness(13, 0));
        }
        d.setItemStack(item);
        d.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.NONE);
        size(d, dx, dy, dz);
        return d;
    }

    private TextDisplay sign(double x, double y, double z, float yaw, double scale, String line, int color) {
        TextDisplay d = art(TextDisplay.class, x, y, z, yaw);
        d.setBackgroundColor(Color.fromARGB(0, 0, 0, 0));
        d.text(Component.text(line, TextColor.color(color)));
        d.setShadowed(true);
        d.setLineWidth(450);
        d.setBrightness(new Display.Brightness(15, 0));
        size(d, scale, scale, scale);
        return d;
    }

    private void button(int x, int y, int z) {
        var lever = (Switch) STONE_BUTTON.createBlockData();
        lever.setAttachedFace(FaceAttachable.AttachedFace.WALL);
        lever.setFacing(BlockFace.SOUTH);
        world.getBlockAt(x, y, z - 1).setType(IRON_BLOCK, false);
        world.getBlockAt(x, y, z).setBlockData(lever, false);
    }

    void build() {
        for (var e : world.getChunkAt(3, 0).getEntities())
            if (e.getScoreboardTags().contains(GantryLab.TAG)) e.remove();
        fill(48, 64, 2, 62, 74, 14, AIR);
        fill(48, 63, 2, 62, 63, 14, SMOOTH_STONE);
        fill(48, 74, 2, 62, 74, 14, GRAY_CONCRETE);
        for (int z : new int[]{4, 14}) {
            fill(48, 64, z, 62, 73, z, BRICKS);
            fill(48, 64, z, 62, 65, z, TUFF_BRICKS);
            fill(48, 66, z, 62, 66, z, POLISHED_ANDESITE);
        }
        for (int x : new int[]{48, 62}) {
            fill(x, 64, 4, x, 73, 14, BRICKS);
            fill(x, 64, 4, x, 65, 14, TUFF_BRICKS);
            fill(x, 66, 4, x, 66, 14, POLISHED_ANDESITE);
            sign(x == 48 ? 49.02 : 61.98, 65.23, 6.5, x == 48 ? -90 : 90, 1.12,
                    x == 48 ? "西廊   /   01" : "东廊   /   02", CREAM);
        }
        for (int x : new int[]{50, 55, 60}) {
            fill(x, 73, 4, x, 73, 14, POLISHED_TUFF);
            if (x != 55) {
                fill(x, 67, 10, x, 67, 10, OCHRE_FROGLIGHT);
                fill(x, 72, 10, x, 72, 10, OCHRE_FROGLIGHT);
            }
            fill(x, 67, 4, x, 67, 4, OCHRE_FROGLIGHT);
            if (x != 55) {
                fill(x, 72, 6, x, 72, 6, PEARLESCENT_FROGLIGHT);
                fill(x, 65, 14, x, 65, 14, OCHRE_FROGLIGHT);
            }
        }
        fill(49, 70, 13, 61, 70, 13, WAXED_WEATHERED_COPPER);
        fill(49, 71, 13, 61, 71, 13, WAXED_EXPOSED_COPPER);
        fill(49, 68, 9, 61, 68, 11, POLISHED_TUFF_SLAB);
        fill(49, 69, 12, 61, 69, 12, WAXED_WEATHERED_COPPER_GRATE);
        for (int x : new int[]{49, 61}) fill(x, 69, 8, x, 73, 8, POLISHED_TUFF);
        fill(50, 69, 8, 52, 69, 8, WAXED_WEATHERED_COPPER_GRATE);
        fill(58, 69, 8, 60, 69, 8, WAXED_WEATHERED_COPPER_GRATE);
        // Fallback ladder reaches the east end of the gallery even if the lift is held upstairs.
        fill(60, 64, 11, 60, 68, 11, POLISHED_TUFF);
        fill(60, 69, 12, 60, 69, 12, AIR);
        for (int y = 64; y < 69; y++) {
            var data = (Directional)LADDER.createBlockData();
            data.setFacing(BlockFace.SOUTH);
            world.getBlockAt(60, y, 12).setBlockData(data, false);
        }
        sign(60.5, 68.2, 12.22, 0, 1, "↑", GOLD);
        for (int x : new int[]{53, 57}) {
            float yaw = x == 53 ? 90 : -90;
            fill(x, 64, 8, x, 73, 8, POLISHED_TUFF);
            fill(x, 66, 5, x, 72, 7, BARRIER);
            fill(x, 67, 10, x, 67, 10, OCHRE_FROGLIGHT);
            fill(x, 72, 10, x, 72, 10, OCHRE_FROGLIGHT);
            fill(x, 73, 4, x, 73, 8, WAXED_EXPOSED_COPPER);
            box(GRAY_CONCRETE, null, x + .5, 66.24, 6.5, 1, .48, 3.);
            side.add(sign(x == 53 ? 52.987 : 58.013, 66.11, 6.5, yaw, .93, "", GOLD));
            box(YELLOW_CONCRETE, "stripe", x == 53 ? 52.72 : 58.28, 64.008, 6.5, .47, .013, 3.);
            for (double z : new double[]{5.06, 7.94})
                box(POLISHED_ANDESITE, null, x == 53 ? 53.91 : 57.09, 70., z, .15, 6, .13);
        }
        // Hoist frame and a light over the slung platform.
        fill(54, 73, 5, 56, 73, 7, POLISHED_TUFF);
        fill(55, 73, 6, 55, 73, 6, PEARLESCENT_FROGLIGHT);
        fill(54, 67, 8, 56, 67, 8, GRAY_CONCRETE);
        fill(54, 68, 8, 56, 68, 8, POLISHED_TUFF_SLAB);
        fill(54, 72, 8, 56, 72, 8, GRAY_CONCRETE);
        for (int y : new int[]{64, 69}) {
            button(57, y + 1, 9);
            button(55, y + 1, 4);
            sign(57.5, y + 2.03, 9.018, 0, 1.0, "呼梯", CREAM);
            sign(55.5, y + 2.10, 5.017, 0, 1.08, y == 64 ? "上行" : "下行", GOLD);
            sign(55.5, y + 3.55, 9.016, 0, 1.05, "F    /    悬吊台", CREAM);
            front.add(sign(55.5, y + 3.12, 9.016, 0, .86, "", GOLD));
            box(YELLOW_CONCRETE, "stripe", 55.5, (y == 64 ? 64 : 68.5) + .008, 9.31, 3., .013, .46);
        }
        deck = box(POLISHED_TUFF, "deck", 55.5, 63.75, 6.5, 3.01, .51, 3.01);
        for (double x : new double[]{54.09, 56.91}) for (double z : new double[]{5.09, 7.91}) {
            var rope = box(IRON_BLOCK, null, x, 68.5, z, .066, 9, .066);
            rope.setInterpolationDuration(1);
            ropes.add(rope);
            box(WAXED_EXPOSED_COPPER, null, x, 72.88, z, .42, .34, .42);
        }
        setLanding(0);
        crossing(false);
        show(64);
    }

    void show(double y) {
        if (y == lastY) return;
        lastY = y;
        deck.teleport(new Location(world, 55.5, y - .245, 6.5));
        for (var rope : ropes) {
            rope.teleport(new Location(world, rope.getX(), (y + 73) / 2, rope.getZ()));
            size(rope, .066, 73 - y, .066);
            rope.setInterpolationDelay(0);
        }
    }

    void setLanding(int open) {
        landing = open;
        fill(54, 64, 8, 56, 66, 8, open == 0 ? AIR : GRATE);
        fill(54, 69, 8, 56, 71, 8, open == 1 ? AIR : GRATE);
    }

    void crossing(boolean allow) {
        cross = allow;
        for (int x : new int[]{53, 57}) fill(x, 64, 5, x, 65, 7, allow ? AIR : GRATE);
        notice(allow ? "净高 2 格    /    通行" : "停步    /    卷扬区", allow ? GREEN : RED);
    }

    void closing(boolean held) {
        notice(held ? "暂停下行    /    请离开" : "请停步    /    即将关闭", GOLD);
    }

    private void notice(String text, int color) {
        var message = Component.text(text, TextColor.color(color));
        for (var label : side) label.text(message);
    }

    void message(String text, boolean warn) {
        for (var label : front) label.text(Component.text(text, TextColor.color(warn ? GOLD : GREEN)));
    }

    private boolean blocking(BoundingBox volume) {
        return !world.getNearbyEntities(volume, e -> e instanceof Item || e instanceof LivingEntity).isEmpty();
    }

    String obstacle(boolean high) {
        // Check the whole swept crossing INCLUDING both 1m-wide side gates, even when only an arm overlaps.
        if (high && blocking(new BoundingBox(53, 63.99, 5, 58, 68.49, 8))) return "PASSAGE";
        if (blocking(new BoundingBox(54, high ? 68.5 : 64, 8, 57, high ? 72 : 67, 9))) return "DOOR";
        return "NONE";
    }

    boolean cross() { return cross; }
    int landing() { return landing; }

    void close() {
        displays.forEach(Entity::remove);
        displays.clear();
    }
}
