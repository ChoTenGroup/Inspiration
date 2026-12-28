package top.choten.inspiration.lift;

import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.BlockFace;
import org.bukkit.block.data.Directional;
import org.bukkit.block.data.FaceAttachable;
import org.bukkit.block.data.type.Slab;
import org.bukkit.block.data.type.Switch;
import org.bukkit.entity.Display;
import static org.bukkit.Material.*;

/** Disposable factory cross-section. A sterile flat world, bounded by floor, walls and catwalks. */
final class Hall {
    static final int IVORY = 0xf1e9ce, AMBER = 0xffbf50, GREEN = 0x83ecd4;
    final World world;
    final Scenery art;

    Hall(World world) {
        this.world = world;
        this.art = new Scenery(world);
    }

    Location lobby() { return new Location(world, .5, 64, 11.5, 180, -9); }
    Location visit(Bay bay, int floor) {
        return new Location(world, bay.center(), bay.feet(floor), floor == 0 ? 7 : 5.5, 180, 0);
    }

    void put(int x, int y, int z, Material mat) {
        var b = world.getBlockAt(x, y, z);
        if (b.getType() != mat) b.setType(mat, false);
    }

    void fill(int x0, int y0, int z0, int x1, int y1, int z1, Material mat) {
        for (int x = x0; x <= x1; x++) for (int z = z0; z <= z1; z++)
            for (int y = y0; y <= y1; y++) put(x, y, z, mat);
    }

    void slab(int x, double top, int z, Material material) {
        var slab = (Slab) material.createBlockData();
        slab.setType(top == Math.floor(top) ? Slab.Type.TOP : Slab.Type.BOTTOM);
        world.getBlockAt(x, (int) Math.ceil(top) - 1, z).setBlockData(slab, false);
    }

    void button(int x, int y, int z, boolean lever, boolean on) {
        var data = (Switch) (lever ? LEVER : STONE_BUTTON).createBlockData();
        data.setAttachedFace(FaceAttachable.AttachedFace.WALL);
        data.setFacing(BlockFace.SOUTH);
        data.setPowered(on);
        world.getBlockAt(x, y, z).setBlockData(data, false);
    }

    void build() {
        // Clearing this bounded volume also recovers an interrupted test that left moving slabs behind.
        for (var entity : world.getEntities())
            if (entity.getScoreboardTags().contains(Scenery.TAG)) entity.remove();
        fill(-32, 62, -6, 31, 75, 13, AIR);
        for (int x = -32; x <= 31; x++) {
            for (int z = -6; z <= 13; z++) {
                int noise = Math.floorMod(x * 89 + z * 43, 23);
                put(x, 63, z, noise == 2 ? ANDESITE : noise == 12 ? POLISHED_TUFF : SMOOTH_STONE);
                put(x, 75, z, x % 5 == 0 ? DEEPSLATE_BRICKS : GRAY_CONCRETE);
                if (x == -32 || x == 31 || z == -6 || z == 13) {
                    fill(x, 64, z, x, 74, z, BRICKS);
                    fill(x, 64, z, x, 65, z, TUFF_BRICKS);
                    put(x, 66, z, POLISHED_ANDESITE);
                }
            }
        }
        // The first landing is a whole block higher than Y68. The rest meet a half-slab bridge.
        for (int x = -31; x <= 30; x++) {
            double h = x < -10 ? 69 : 68.5;
            for (int z = 3; z <= 6; z++) slab(x, h, z, POLISHED_TUFF_SLAB);
            put(x, 69, 6, BARRIER);
            if (Math.floorMod(x, 3) == 0)
                art.box(WAXED_WEATHERED_COPPER, null, x + .5, h + .57, 6.47, .1, 1.14, .13);
            // Lower route passes under the gallery, with beams and hangers sharing its support line.
            if (x % 10 == 0) {
                fill(x, 64, 2, x, 74, 2, POLISHED_ANDESITE);
                fill(x, 68, -5, x, 74, -5, POLISHED_ANDESITE);
                fill(x, 74, -5, x, 74, 12, POLISHED_TUFF);
                fill(x, 64, 12, x, 74, 12, POLISHED_ANDESITE);
                fill(x, 69, 6, x, 73, 6, IRON_CHAIN);
                lamp(x, 67, 4);
            }
        }
        for (double y : new double[]{.53, 1.09}) {
            art.box(WAXED_EXPOSED_COPPER, null, -20.5, 69 + y, 6.47, 21, .08, .13);
            art.box(WAXED_EXPOSED_COPPER, null, 10.5, 68.5 + y, 6.47, 41, .08, .13);
        }
        for (int x = -30; x <= 30; x += 5) {
            for (int z : new int[]{-3, 4, 10}) {
                if (x == 25 && z == -3) continue; // mast
                int base = z == 4 ? 73 : 71;
                fill(x, base + 1, z, x, 74, z, IRON_CHAIN);
                lamp(x, base, z);
            }
        }
        // Pipe banks, a quiet service corridor, and access to the same bridge if power is isolated.
        fill(-31, 70, 11, 30, 70, 11, WAXED_WEATHERED_COPPER);
        fill(-31, 72, 11, 30, 72, 11, WAXED_EXPOSED_COPPER);
        for (int x = -30; x <= 30; x += 5) {
            put(x, 70, 11, POLISHED_TUFF);
            put(x, 72, 11, POLISHED_TUFF);
            put(x, 70, 12, OCHRE_FROGLIGHT);
        }
        for (int x = -29; x <= 29; x++) {
            if (x % 5 != 0) put(x, 63, 8, x % 2 == 0 ? YELLOW_TERRACOTTA : BLACK_TERRACOTTA);
        }
        for (Bay bay : Bay.values()) buildShaft(bay);
        bypass();
        disused();
    }

    void lamp(int x, int y, int z) {
        put(x, y, z, LIGHT);
        art.box(POLISHED_ANDESITE, null, x + .5, y + .89, z + .5, 2.72, .22, .46);
        art.box(WHITE_CONCRETE, null, x + .5, y + .745, z + .5, 2.45, .12, .31)
                .setBrightness(new Display.Brightness(15, 0));
    }

    private void ladder(int x, int z, int from, int to) {
        for (int y = from; y < to; y++) {
            put(x, y, z - 1, POLISHED_TUFF);
            Directional ladder = (Directional) LADDER.createBlockData();
            ladder.setFacing(BlockFace.SOUTH);
            world.getBlockAt(x, y, z).setBlockData(ladder, false);
        }
    }

    private void bypass() {
        // Climb straight over the top rung. Both side steps meet the bridge without jumping.
        fill(20, 69, 2, 20, 73, 2, AIR);
        fill(19, 68, 1, 21, 68, 2, POLISHED_TUFF);
        fill(19, 69, 0, 21, 69, 0, IRON_BARS);
        for (int x : new int[]{18, 22}) fill(x, 69, 1, x, 69, 2, IRON_BARS);
        ladder(20, 3, 64, 69);
        art.box(GRAY_CONCRETE, null, 20.5, 67.51, 3.25, 2.82, .54, .1);
        art.label(20.5, 67.38, 3.31, 0, 1.03, "检修梯   ↑   02", AMBER);
    }

    /** A stopped car is itself a landing. The player can step off on either side. */
    private void disused() {
        for (int x : new int[]{-28, -24}) {
            for (int z : new int[]{-1, 2}) fill(x, 64, z, x, 73, z, POLISHED_TUFF);
            for (int z : new int[]{0, 1}) fill(x, 64, z, x, 68, z, WAXED_WEATHERED_COPPER_GRATE);
        }
        fill(-28, 73, -1, -24, 73, 2, WAXED_EXPOSED_COPPER);
        fill(-27, 66, 0, -25, 66, 2, POLISHED_TUFF);
        art.box(POLISHED_TUFF, "deck", -25.5, 66.755, 1.5, 3.01, .51, 3.01);
        for (int x : new int[]{-27, -25}) for (int z : new int[]{0, 2}) {
            fill(x, 67, z, x, 72, z, IRON_CHAIN);
        }
        // Ladder, idle car at +3, second ladder, turn right onto the upper return.
        put(-26, 68, 3, AIR);
        fill(-27, 68, -2, -22, 68, -1, POLISHED_TUFF);
        fill(-23, 68, 0, -22, 68, 2, POLISHED_TUFF);
        fill(-27, 69, -3, -22, 69, -3, IRON_BARS);
        fill(-21, 69, -2, -21, 69, 2, IRON_BARS);
        fill(-28, 69, -2, -28, 69, 1, IRON_BARS);
        fill(-27, 69, 3, -27, 69, 3, IRON_BARS);
        fill(-25, 69, 3, -25, 69, 3, IRON_BARS);
        put(-24, 69, -1, AIR);
        put(-24, 70, -1, AIR);
        ladder(-26, 3, 64, 67);
        ladder(-26, 0, 67, 69);
        art.box(GRAY_CONCRETE, null, -25.5, 67.54, 3.27, 3.2, .57, .14);
        art.label(-25.5, 67.39, 3.35, 0, 1.1, "旧井   /   停用", AMBER);
        art.label(-25.5, 68.31, .015, 0, .9, "↑", AMBER);
    }

    private void buildShaft(Bay bay) {
        int x = bay.x;
        boolean sealed = bay == Bay.A;
        fill(x - 1, 61, -1, x + 1, 61, 1, GRAY_CONCRETE);
        fill(x - 1, 62, -1, x + 1, 73, 1, AIR);
        for (int y = 62; y <= 73; y++) {
            for (int sign : new int[]{-1, 1}) {
                int wall = x + sign * 2;
                put(wall, y, -2, POLISHED_TUFF);
                put(wall, y, 2, POLISHED_TUFF);
                for (int z = -1; z <= 1; z++)
                    put(wall, y, z, sealed ? LIGHT_GRAY_CONCRETE :
                            (z == 0 ? GRAY_STAINED_GLASS : WAXED_WEATHERED_COPPER_GRATE));
            }
            for (int u = -1; u <= 1; u++) {
                put(x + u, y, -2, u == 0 ? GRAY_CONCRETE :
                        (sealed ? POLISHED_ANDESITE : WAXED_OXIDIZED_COPPER));
                put(x + u, y, 2, POLISHED_TUFF);
            }
        }
        fill(x - 1, 73, -1, x + 1, 73, 1, POLISHED_TUFF);
        put(x, 73, 0, PEARLESCENT_FROGLIGHT);
        if (sealed) {
            fill(x - 1, 67, -1, x + 1, 67, 1, POLISHED_TUFF);
            put(x, 67, 0, PEARLESCENT_FROGLIGHT);
            fill(x - 1, 72, -1, x + 1, 72, 1, POLISHED_TUFF);
            put(x, 72, 0, PEARLESCENT_FROGLIGHT);
        } else if (bay == Bay.E) {
            // Three open sides. The deck can be walked off, including in midair.
            fill(x - 2, 64, -2, x + 2, 73, 1, AIR);
            fill(x - 2, 63, -2, x + 2, 63, 1, POLISHED_ANDESITE);
            fill(x - 1, 60, -1, x + 1, 62, 1, POLISHED_TUFF);
            fill(x + 1, 64, -3, x + 1, 72, -3, POLISHED_TUFF);
            art.label(x + .5, 72.26, 1.98, 180, 1.1, "检修桥   /   +4.50", AMBER);
            art.box(POLISHED_ANDESITE, "ruler", x + 1.01, 67, -2.5, .06, 6, .56);
            art.box(POLISHED_ANDESITE, "ruler", x + 1.13, 67, -1.976, .19, 6, .054);
            art.box(WAXED_EXPOSED_COPPER, null, x + 1.94, 68.5, -1.953, .08, 9, .08);
            lamp(x, 72, -1);
            fill(x, 73, -1, x, 74, -1, IRON_CHAIN);
            put(x - 1, 68, -3, LIGHT);
            put(x - 2, 65, 0, LIGHT);
            put(x + 2, 65, 0, LIGHT);
            art.label(x + .5, 67.35, 1.982, 180, 1.08, "E    /    地坪", IVORY);
        } else {
            for (int sign : new int[]{-1, 1}) {
                art.box(IRON_BLOCK, null, bay.center() + sign * 1.49, 67.5, -.65, .065, 10, .11);
                art.box(IRON_BLOCK, null, bay.center() + sign * 1.49, 67.5, 1.65, .065, 10, .11);
            }
            put(x, 67, -2, OCHRE_FROGLIGHT);
        }
        for (int f = 0; f < 2; f++) {
            int h = bay.threshold(f);
            for (int u = -1; u <= 1; u++) {
                slab(x + u, bay.feet(f), 2, SMOOTH_STONE_SLAB);
                put(x + u, h + 3, 2, GRAY_CONCRETE);
            }
            put(x + 2, h + 1, 2, IRON_BLOCK);
            // Keep the control in a recess so no moving slab can replace it.
            put(x + 1, h + 1, -3, IRON_BLOCK);
            if (bay != Bay.E) {
                put(x - 1, h + 2, -2, OCHRE_FROGLIGHT);
                put(x, h + 2, -2, GRAY_CONCRETE);
            }
            button(x + 2, h + 1, 3, false, false);
            button(x + 1, h + 1, -2, false, false);
            art.label(x + 2.5, h + 2.08, 3.02, 0, 1.12, "呼梯", IVORY);
            art.label(x + 1.5, h + (bay == Bay.E ? 2.1 : 1.99), bay == Bay.E ? -1.96 : -.97,
                    0, 1, f == 0 ? "上行" : "下行", AMBER);
            if (bay != Bay.E) art.label(x + .5, h + 1.41, -.97, 0, 1.4, bay.name(), IVORY);
            art.label(x + .5, h + 3.24, 3.02, 0, 1.36,
                    bay.name() + "   /   " + bay.title + "    " + (f == 0 ? "01" : "02"), IVORY);
            if (f == 0) {
                put(x - 2, h + 1, 2, GRAY_CONCRETE);
                art.label(x - 1.5, h + 2.04, 3.02, 0, .92, "电源", AMBER);
                put(x, 66, 4, LIGHT);
                put(x + 2, 66, 4, LIGHT);
            }
        }
        art.box(YELLOW_CONCRETE, "stripe", x + .5, 64.007, 3.32, 3.0, .012, .44);
        art.box(YELLOW_CONCRETE, "stripe", x + .5, bay.feet(1) + .007, 3.32, 3, .012, .44);
    }

    /** A half-block thick, walkable 3x3 deck. Only touches the dedicated shaft interior. */
    void place(Bay bay, double height) {
        for (int x = bay.x - 1; x <= bay.x + 1; x++)
            for (int z = -1; z <= 1; z++) slab(x, height, z, POLISHED_TUFF_SLAB);
    }

    void erase(Bay bay, double height) {
        int y = (int) Math.ceil(height) - 1;
        fill(bay.x - 1, y, -1, bay.x + 1, y, 1, AIR);
    }

    void close() { art.clear(); }
}
