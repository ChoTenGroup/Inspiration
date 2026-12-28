package top.choten.inspiration.lift;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.TextDisplay;
import org.bukkit.inventory.ItemStack;
import org.joml.Matrix4f;

/** All detail is non-persistent. The gate and the platform have separate, explicit physics. */
final class Scenery {
    static final String TAG = "lift_lab";
    private final World world;
    private final List<Entity> owned = new ArrayList<>();

    Scenery(World world) { this.world = world; }

    int count() { return owned.size(); }

    private <E extends Display> E display(Location at, Class<E> type, Consumer<E> init) {
        E entity = world.spawn(at, type, e -> {
            e.setPersistent(false);
            e.setGravity(false);
            e.setInvulnerable(true);
            e.setViewRange(1.5f);
            e.setTeleportDuration(1);
            e.addScoreboardTag(TAG);
            init.accept(e);
        });
        owned.add(entity);
        return entity;
    }

    static ItemStack skin(Material fallback, String model) {
        var item = ItemStack.of(fallback);
        if (model != null) item.editMeta(m -> {
            var data = m.getCustomModelDataComponent();
            data.setStrings(List.of("lift:" + model));
            m.setCustomModelDataComponent(data);
        });
        return item;
    }

    ItemDisplay box(Material fallback, String model, double x, double y, double z,
                    double width, double height, double depth) {
        return display(new Location(world, x, y, z), ItemDisplay.class, e -> {
            e.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.NONE);
            e.setItemStack(skin(fallback, model));
            if (model != null) e.setBrightness(new Display.Brightness(13, 0));
            resize(e, width, height, depth);
        });
    }

    static void resize(Display e, double x, double y, double z) {
        e.setTransformationMatrix(new Matrix4f().scaling((float) x, (float) y, (float) z));
    }

    TextDisplay label(double x, double y, double z, float yaw, double size, String title, int rgb) {
        return display(new Location(world, x, y, z, yaw, 0), TextDisplay.class, e -> {
            e.text(Component.text(title, TextColor.color(rgb)));
            e.setBackgroundColor(Color.fromARGB(0, 0, 0, 0));
            e.setShadowed(false);
            e.setLineWidth(420);
            e.setBrightness(new Display.Brightness(14, 0));
            resize(e, size, size, size);
        });
    }

    void clear() {
        for (var e : owned) if (e.isValid()) e.remove();
        owned.clear();
    }
}
