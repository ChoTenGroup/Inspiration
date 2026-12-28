package top.choten.inspiration.lift;

import java.util.ArrayList;
import java.util.List;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.ItemDisplay;
import static top.choten.inspiration.lift.Bay.*;

/** The deck graphics persist across docking. Removing every display would leave the physics intact. */
final class PlatformView {
    private record Part(ItemDisplay entity, double x, double offset, double z) {}
    private final List<Part> parts = new ArrayList<>();
    private final Hall hall;
    private final Bay bay;
    private final ItemDisplay bellows;
    private double last = Double.NaN;

    PlatformView(Hall hall, Bay bay) {
        this.hall = hall;
        this.bay = bay;
        if (bay == A) {
            // The rooms stay put. Even the underside of the deck is identical.
            deck(A.feet(0));
            deck(A.feet(1));
        } else {
            parts.add(new Part(deck(BASE), bay.center(), -.245, .5));
        }
        if (bay == B) {
            for (int side : new int[]{-1, 1}) {
                double x = B.center() + side * 1.39;
                for (double z : new double[]{-.83, 1.83}) rail(x, 1.25, z, .085, 2.51, .085);
                for (double y : new double[]{.58, 1.12}) rail(x, y, .5, .08, .075, 2.74);
                rail(x, 2.48, .5, .13, .11, 2.78);
            }
            rail(B.center(), 2.47, .5, 2.9, .13, .18);
        }
        if (bay == E) {
            bellows = hall.art.box(Material.BLACK_CONCRETE, "bellows", E.center(), BASE - .5, .5, 2.995, .1, 2.995);
            bellows.setInterpolationDuration(1);
        } else bellows = null;
    }

    private ItemDisplay deck(double y) {
        return hall.art.box(Material.POLISHED_TUFF, "deck", bay.center(), y - .245, .5, 3.01, .51, 3.01);
    }

    private void rail(double x, double dy, double z, double w, double h, double d) {
        var bar = hall.art.box(Material.WAXED_EXPOSED_COPPER, null, x, BASE + dy, z, w, h, d);
        parts.add(new Part(bar, x, dy, z));
    }

    void move(double y) {
        if (y == last) return;
        last = y;
        for (var p : parts) p.entity.teleport(new Location(hall.world, p.x, y + p.offset, p.z));
        if (bellows != null) {
            double height = Math.max(.02, y - BASE - .44);
            bellows.teleport(new Location(hall.world, E.center(), y - .49 - height / 2, .5));
            Scenery.resize(bellows, 2.995, height, 2.995);
            bellows.setInterpolationDelay(0);
        }
    }
}
