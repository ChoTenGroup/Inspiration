package top.choten.inspiration.lift;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.TextDisplay;
import org.bukkit.util.BoundingBox;

final class Gate {
    private final Hall hall;
    private final Bay bay;
    private final int floor;
    private final int y;
    private final double height;
    private final ItemDisplay curtain;
    private final TextDisplay signal;
    private int previous = -1;
    private boolean locked;
    private String lastMessage = "";

    Gate(Hall hall, Bay bay, int floor) {
        this.hall = hall;
        this.bay = bay;
        this.floor = floor;
        this.y = bay.threshold(floor);
        this.height = y + 3 - bay.feet(floor);
        curtain = hall.art.box(Material.IRON_BLOCK, "shutter", bay.center(), y + 1.5, 2.5, 3, 3, .99);
        curtain.setInterpolationDuration(1);
        signal = hall.art.label(bay.x - 1.5, y + 2.53, 3.02, 0, 1.12, "", Hall.GREEN);
    }

    boolean obstructed() {
        BoundingBox door = new BoundingBox(bay.x - 1.02, bay.feet(floor), 1.98,
                bay.x + 2.02, y + 3, 3.02);
        return hall.world.getPlayers().stream().anyMatch(p -> !p.isDead() && p.getBoundingBox().overlaps(door));
    }

    void draw(Controller c, boolean isolated) {
        int opening = c.floor() == floor ? c.aperture() : 0;
        String message = isolated ? "隔离" : !c.powered() ? "停电" : switch (c.phase()) {
            case OPEN -> c.pending() ? "待发" : c.floor() == floor ? "就绪" : "呼叫";
            case OPENING -> "开门";
            case CLOSING -> "关门";
            case RUN -> c.floor() == 0 ? "上行" : "下行";
            case DOCKING -> "平层";
        };
        if (!message.equals(lastMessage)) {
            int color = !c.powered() ? 0xff6951 : c.floor() == floor && c.phase() == Controller.Phase.OPEN
                    ? Hall.GREEN : Hall.AMBER;
            signal.text(Component.text(message, TextColor.color(color)));
            lastMessage = message;
        }
        // Closing leaves the light curtain live. Only commit solid collision once fully shut.
        boolean seal = opening == 0 || (locked && opening < Controller.DOOR);
        if (previous == -1 || seal != locked) {
            hall.fill(bay.x - 1, y, 2, bay.x + 1, y + 2, 2, seal ? Material.BARRIER : Material.AIR);
            locked = seal;
        }
        if (opening == previous) return;
        double h = Math.max(.012, (1 - Kinematics.smooth(opening / (double) Controller.DOOR)) * height);
        Scenery.resize(curtain, 2.998, h, .99);
        curtain.setInterpolationDelay(0);
        curtain.teleport(new Location(hall.world, bay.center(), y + 3 - h * .5, 2.5));
        previous = opening;
    }

    boolean locked() { return locked; }
}
