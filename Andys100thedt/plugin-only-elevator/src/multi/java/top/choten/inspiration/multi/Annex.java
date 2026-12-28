package top.choten.inspiration.multi;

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
import org.bukkit.block.data.type.Slab;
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

/** Floors 0 and 2 face south. The intermediate west gallery is directly over a live passage. */
final class Annex {
    private static final int CREAM = 0xffedd3, GREEN = 0x7affe0, GOLD = 0xffc15b, RED = 0xff8868;
    private static final Material GRATE = WAXED_EXPOSED_COPPER_GRATE;
    private final World world;
    private final List<Display> displays = new ArrayList<>();
    private final List<ItemDisplay> ropes = new ArrayList<>();
    private final List<TextDisplay> side = new ArrayList<>(), front = new ArrayList<>();
    private final List<TextDisplay> labels = new ArrayList<>();
    private static final int[] BUTTON_Y = {65, 68, 70};
    private TextDisplay car;
    private ItemDisplay deck;
    private final boolean half;
    private boolean cross;
    private int landing = -1;
    private double lastY = Double.NaN;

    Annex(World world, double middle) { this.world = world; this.half = middle == 66.5; }

    private void fill(int x, int y, int z, int endX, int endY, int endZ, Material type) {
        for (int i = x; i <= endX; i++) for (int j = y; j <= endY; j++)
            for (int k = z; k <= endZ; k++) {
                var block = world.getBlockAt(i, j, k);
                if (block.getType() != type) block.setType(type, false);
            }
    }

    private <D extends Display> D art(Class<D> type, double x, double y, double z, float yaw) {
        D d = world.spawn(new Location(world, x, y, z, yaw, 0), type, e -> {
            e.addScoreboardTag(MultiStopLab.TAG);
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
        for (var e : world.getChunkAt(4, 0).getEntities())
            if (e.getScoreboardTags().contains(MultiStopLab.TAG)) e.remove();
        fill(64, 64, 2, 79, 74, 15, AIR);
        fill(64, 63, 2, 79, 63, 15, SMOOTH_STONE);
        fill(64, 74, 2, 79, 74, 15, GRAY_CONCRETE);
        for (int z : new int[]{3, 15}) {
            fill(64, 64, z, 79, 73, z, BRICKS);
            fill(64, 64, z, 79, 65, z, TUFF_BRICKS);
            fill(64, 66, z, 79, 66, z, POLISHED_ANDESITE);
        }
        for (int x : new int[]{64, 79}) {
            fill(x, 64, 3, x, 73, 15, BRICKS);
            fill(x, 64, 3, x, 65, 15, TUFF_BRICKS);
            fill(x, 66, 3, x, 66, 15, POLISHED_ANDESITE);
        }
        for (int x : new int[]{65, 68, 71, 74, 77}) {
            fill(x, 73, 3, x, 73, 15, POLISHED_TUFF);
            fill(x, 71, 3, x, 71, 3, OCHRE_FROGLIGHT);
            fill(x, 65, 15, x, 65, 15, OCHRE_FROGLIGHT);
            for (int z : new int[]{6, 10, 13}) {
                if (x != 71 || z > 6) {
                    fill(x, 72, z, x, 72, z, PEARLESCENT_FROGLIGHT);
                    box(GRAY_CONCRETE, null, x + .5, 72.82, z + .5, 1.28, .38, 1.28);
                }
            }
        }
        for (int x : new int[]{69, 74, 76, 78})
            fill(x, 67, 10, x, 67, 10, OCHRE_FROGLIGHT);
        for (int x : new int[]{70, 72, 75, 78}) {
            fill(x, 69, 8, x, 73, 8, WAXED_WEATHERED_COPPER);
        }
        fill(65, 70, 14, 78, 70, 14, WAXED_WEATHERED_COPPER);
        fill(65, 71, 14, 78, 71, 14, WAXED_EXPOSED_COPPER);
        fill(65, 65, 3, 68, 65, 3, OCHRE_FROGLIGHT);
        fill(76, 66, 3, 78, 66, 3, OCHRE_FROGLIGHT);
        fill(69, 68, 9, 78, 68, 11, POLISHED_TUFF_SLAB);
        fill(69, 69, 12, 78, 69, 12, WAXED_WEATHERED_COPPER_GRATE);
        fill(69, 69, 9, 69, 69, 11, WAXED_WEATHERED_COPPER_GRATE);
        fill(74, 69, 8, 78, 69, 8, WAXED_WEATHERED_COPPER_GRATE);
        // The east ladder provides a separate return. The middle gallery has its own stairs.
        fill(77, 64, 11, 77, 68, 11, POLISHED_TUFF);
        fill(77, 69, 12, 77, 69, 12, AIR);
        for (int y = 64; y < 69; y++) {
            var data = (Directional)LADDER.createBlockData();
            data.setFacing(BlockFace.SOUTH);
            world.getBlockAt(77, y, 12).setBlockData(data, false);
        }
        sign(77.5, 68.2, 12.22, 0, 1, "2   ↑   桥", GOLD);
        gallery();
        shaft();
        controls();
        doors(0);
        show(64);
    }

    private void gallery() {
        // Exactly two air cells under the west gallery. The stairs do not occupy the crossing.
        fill(65, 66, 4, 68, 66, 8, POLISHED_TUFF_SLAB);
        for (int x = 65; x <= 67; x++) for (int i = 0; i < 4; i++) {
            int z = 12 - i, y = 64 + i / 2;
            if (y > 64) fill(x, 64, z, x, y - 1, z, TUFF_BRICKS);
            var slab = (Slab)POLISHED_TUFF_SLAB.createBlockData();
            slab.setType(i % 2 == 0 ? Slab.Type.BOTTOM : Slab.Type.TOP);
            world.getBlockAt(x, y, z).setBlockData(slab, false);
        }
        for (int x : new int[]{65, 68}) {
            fill(x, 70, 5, x, 73, 5, IRON_CHAIN);
            fill(x, 70, 8, x, 73, 8, IRON_CHAIN);
        }
        box(WAXED_EXPOSED_COPPER, null, 66.5, 70.5, 8.5, 3.95, .25, .34);
        sign(66.5, 66.35, 12.90, 0, 1.15, "1    ↑    中层西廊", CREAM);
        sign(68.5, 65.95, 9.01, 0, .82, "台下  ↑", GREEN);
        sign(65.03, 65.08, 6.5, -90, .94, "西廊下方", CREAM);
        sign(78.96, 65.08, 6.5, 90, 1, "东廊   /   0", CREAM);
        box(YELLOW_CONCRETE, "stripe", 68.75, 66.51, 6.5, .48, .015, 3);
        if (half) fill(69, 66, 5, 69, 66, 7, POLISHED_TUFF_SLAB);
    }

    private void shaft() {
        for (int x : new int[]{69, 73}) {
            boolean west = x == 69;
            fill(x, 64, 8, x, 73, 8, POLISHED_TUFF);
            fill(x, 64, 4, x, 73, 4, POLISHED_TUFF);
            fill(x, west ? 70 : 66, 5, x, 72, 7, LIGHT_GRAY_STAINED_GLASS);
            fill(x, 73, 4, x, 73, 8, WAXED_EXPOSED_COPPER);
            side.add(sign(west ? 68.99 : 74.01, 65.65, 6.5, west ? 90 : -90, .8, "", GOLD));
            box(YELLOW_CONCRETE, "stripe", west ? 68.72 : 74.28, 64.008, 6.5, .47, .013, 3.);
            for (double z : new double[]{5.06, 7.94})
                box(POLISHED_ANDESITE, null, west ? 69.91 : 73.09, 70., z, .14, 6, .13);
        }
        fill(70, 73, 5, 72, 73, 7, POLISHED_TUFF);
        fill(71, 73, 6, 71, 73, 6, PEARLESCENT_FROGLIGHT);
        fill(70, 67, 8, 72, 67, 8, GRAY_CONCRETE);
        fill(70, 68, 8, 72, 68, 8, POLISHED_TUFF_SLAB);
        fill(70, 72, 8, 72, 72, 8, GRAY_CONCRETE);
        // Recess the six buttons into a continuous rear wall. A one-block service void behind
        // the moving deck would let someone walk out of the shaft between stops.
        fill(70, 64, 4, 72, 73, 4, WAXED_WEATHERED_COPPER);
        fill(71, 64, 4, 71, 73, 4, POLISHED_TUFF);
        for (int y : BUTTON_Y) fill(71, y, 4, 71, y, 4, OCHRE_FROGLIGHT);
        deck = box(POLISHED_TUFF, "deck", 71.5, 63.75, 6.5, 3.01, .51, 3.01);
        for (double x : new double[]{70.09, 72.91}) for (double z : new double[]{5.09, 7.91}) {
            var rope = box(IRON_BLOCK, null, x, 68.5, z, .066, 9, .066);
            rope.setInterpolationDuration(1);
            ropes.add(rope);
            box(WAXED_EXPOSED_COPPER, null, x, 72.88, z, .42, .34, .42);
        }
    }

    private void controls() {
        for (int i : new int[]{0, 2}) {
            int y = i == 0 ? 64 : 69;
            button(73, y + 1, 9);
            sign(73.5, y + 2.07, 9.018, 0, 1, "呼梯", CREAM);
            sign(71.5, y + 3.54, 9.017, 0, .99, i == 0 ? "M    /    0   地坪" : "M    /    2   检修桥", CREAM);
            front.add(sign(71.5, y + 3.11, 9.016, 0, .9, "", GOLD));
            box(YELLOW_CONCRETE, "stripe", 71.5, (i == 0 ? 64 : 68.5) + .008, 9.31, 3., .013, .46);
        }
        button(68, 68, 4);
        sign(68.5, 69.09, 4.02, 0, 1, "1  呼梯", CREAM);
        sign(68.98, 70.54, 6.5, 90, 1.04, "M    /    1   西廊", CREAM);
        front.add(sign(68.97, 70.10, 6.5, 90, .91, "", GOLD));
        for (int y : BUTTON_Y) {
            labels.add(sign(70.5, y + 1.12, 5.02, 0, 1, "", GOLD));
            labels.add(sign(72.5, y + 1.12, 5.02, 0, 1, "", GOLD));
        }
        car = sign(71.5, 65.77, 5.025, 0, 1.1, "", CREAM);
        car.setBackgroundColor(Color.fromARGB(214, 22, 28, 32));
    }

    private void panel(int open) {
        // Only offer the two choices reachable from this landing. At the bridge the
        // previous stop's labels would otherwise be visible just above the deck.
        for (int i = 0; i < BUTTON_Y.length; i++) {
            int y = BUTTON_Y[i];
            for (int x : new int[]{70, 72}) {
                if (i == open) button(x, y, 4);
                else fill(x, y, 4, x, y, 4, WAXED_WEATHERED_COPPER);
            }
            labels.get(i * 2).text(Component.text(i != open ? "" : i == 0 ? "1  西廊" : "0  地坪", TextColor.color(GOLD)));
            labels.get(i * 2 + 1).text(Component.text(i != open ? "" : i == 2 ? "1  西廊" : "2  桥", TextColor.color(GOLD)));
        }
        if (open >= 0) car.text(Component.empty());
    }

    void show(double y) {
        if (y == lastY) return;
        lastY = y;
        deck.teleport(new Location(world, 71.5, y - .245, 6.5));
        car.teleport(new Location(world, 71.5, y + 1.77, 5.025));
        for (var rope : ropes) {
            rope.teleport(new Location(world, rope.getX(), (y + 73) / 2, rope.getZ()));
            size(rope, .066, 73 - y, .066);
            rope.setInterpolationDelay(0);
        }
    }

    void doors(int open) {
        landing = open;
        panel(open);
        fill(70, 64, 8, 72, 66, 8, open == 0 ? AIR : GRATE);
        fill(69, half ? 67 : 66, 5, 69, 69, 7, open == 1 ? AIR : GRATE);
        fill(70, 69, 8, 72, 71, 8, open == 2 ? AIR : GRATE);
        crossing(open == 2);
    }

    void crossing(boolean allow) {
        cross = allow;
        for (int x : new int[]{69, 73}) fill(x, 64, 5, x, 65, 7, allow ? AIR : GRATE);
        notice(allow ? "净高 2 格    /    通行" : "停步    /    卷扬区", allow ? GREEN : RED);
    }

    void closing(boolean held) {
        notice(held ? "暂停下行    /    请离开" : "请停步    /    即将关闭", GOLD);
    }

    private void notice(String text, int color) {
        var msg = Component.text(text, TextColor.color(color));
        for (var d : side) d.text(msg);
    }

    void message(String text, boolean warn) {
        var msg = Component.text(text, TextColor.color(warn ? GOLD : GREEN));
        for (var d : front) d.text(msg);
        car.text(landing == -1 ? msg : Component.empty());
    }

    private boolean blocked(BoundingBox box) {
        return !world.getNearbyEntities(box, e -> e instanceof Item || e instanceof LivingEntity).isEmpty();
    }

    String obstacle(int floor) {
        if (floor == 2 && (blocked(new BoundingBox(69, 63.99, 5, 74, 66, 8))
                || blocked(new BoundingBox(70, 64, 5, 73, 68.49, 8)))) return "PASSAGE";
        if (floor == 1) return blocked(new BoundingBox(69, 66, 5, 70, 70, 8)) ? "MID" : "NONE";
        return blocked(new BoundingBox(70, floor == 2 ? 68.5 : 64, 8, 73, floor == 2 ? 72 : 67, 9))
                ? "DOOR" : "NONE";
    }

    boolean cross() { return cross; }
    int landing() { return landing; }

    void close() {
        displays.forEach(Entity::remove);
        displays.clear();
    }
}
