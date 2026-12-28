package top.choten.inspiration.lift;

import java.util.List;
import java.util.Locale;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Location;
import org.bukkit.Sound;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import static top.choten.inspiration.lift.Controller.Phase.*;

final class Shaft {
    final Bay bay;
    final Controller ctrl;
    private final Hall hall;
    private final LiftLab plugin;
    private final Gate[] gates;
    private final PlatformView platform;
    private final Valve valve;
    private boolean breaker;
    private Ride ride;

    Shaft(LiftLab plugin, Hall hall, Bay bay, int floor, boolean power) {
        this.plugin = plugin;
        this.hall = hall;
        this.bay = bay;
        valve = bay == Bay.E ? new Valve(hall, plugin.getConfig().getBoolean("E.valve", true)) : null;
        breaker = power;
        ctrl = new Controller(bay, floor, breaker && supplied());
        gates = new Gate[]{new Gate(hall, bay, 0), new Gate(hall, bay, 1)};
        platform = new PlatformView(hall, bay);
        prepare();
    }

    private void prepare() {
        if (bay == Bay.A) {
            hall.place(bay, bay.feet(0));
            hall.place(bay, bay.feet(1));
        } else {
            for (int y = Bay.BASE - 1; y <= Math.ceil(bay.feet(1)) - 1; y++)
                hall.fill(bay.x - 1, y, -1, bay.x + 1, y, 1, org.bukkit.Material.AIR);
            if (bay == Bay.E) Hydraulic.park(hall, ctrl.floor());
            else hall.place(bay, bay.feet(ctrl.floor()));
        }
        hall.button(bay.x - 2, Bay.BASE + 1, 3, true, breaker);
        platform.move(bay.feet(ctrl.floor()));
        draw();
    }

    private void draw() {
        for (var gate : gates) gate.draw(ctrl, !supplied());
    }

    private void sound(Sound sound, float volume, float pitch) {
        hall.world.playSound(new Location(hall.world, bay.center(), bay.feet(ctrl.floor()) + 1, 1),
                sound, volume, pitch);
    }

    private List<Player> inside() {
        return hall.world.getPlayers().stream().filter(p -> !p.isDead() && bay.inside(p.getX(), p.getZ())
                && p.getY() >= bay.feet(ctrl.floor()) - .1 && p.getY() < bay.feet(ctrl.floor()) + 3).toList();
    }

    boolean blocked() {
        return gates[ctrl.floor()].obstructed() || inside().stream().anyMatch(p ->
                Math.abs(p.getY() - bay.feet(ctrl.floor())) > .04 || p.isInsideVehicle() || p.isFlying());
    }

    private void update() {
        var before = ctrl.phase();
        boolean check = before == CLOSING || (before == OPEN && ctrl.pending());
        ctrl.tick(check && blocked());
        draw();
        if (before != ctrl.phase()) {
            plugin.getLogger().info("PHASE " + bay + " " + ctrl.phase() + " floor=" + ctrl.floor());
            switch (ctrl.phase()) {
                case CLOSING -> sound(Sound.BLOCK_IRON_DOOR_CLOSE, .6f, .7f);
                case RUN -> {
                    if (!gates[0].locked() || !gates[1].locked()) throw new IllegalStateException("Unlocked gate");
                    ride = new Ride(plugin, hall, bay, ctrl.floor(), inside(), platform, ctrl.profile());
                    ride.board();
                    sound(Sound.BLOCK_PISTON_EXTEND, .56f, .7f);
                }
                case DOCKING -> sound(Sound.BLOCK_PISTON_CONTRACT, .62f, .75f);
                case OPENING -> {
                    sound(Sound.BLOCK_IRON_DOOR_OPEN, .6f, .8f);
                    if (before == CLOSING) plugin.getLogger().info("OBSTRUCTION " + bay);
                }
                case OPEN -> {
                    sound(Sound.BLOCK_NOTE_BLOCK_BELL, .48f, 1.25f);
                    plugin.saveStations();
                }
            }
        }
        if (ride != null && (before == RUN || before == DOCKING)) {
            ride.tick(ctrl.elapsed());
            if (ctrl.phase() == OPENING) {
                ride.finish(true);
                ride = null;
            } else if (ctrl.elapsed() % 14 == 0 && ctrl.phase() == RUN) {
                sound(Sound.BLOCK_CHAIN_HIT, .35f, .6f);
            }
        }
    }

    void tick() {
        try {
            update();
        } catch (RuntimeException e) {
            plugin.getLogger().log(java.util.logging.Level.SEVERE, "Emergency stop " + bay, e);
            reset(ctrl.floor(), false);
        }
    }

    void reset(int at, boolean power) {
        if (ride != null) {
            ride.finish(false);
            ride = null;
        }
        for (Player p : hall.world.getPlayers()) {
            if (bay.inside(p.getX(), p.getZ()) && p.getY() >= 60 && p.getY() < 74)
                p.teleport(hall.visit(bay, at));
        }
        if (valve != null && power) valve.set(true);
        breaker = power;
        ctrl.reset(at, breaker && supplied());
        prepare();
    }

    void shutdown() {
        if (ride != null) {
            ride.finish(false);
            ride = null;
        }
    }

    boolean owns(Player p) { return ride != null && ride.riding(p); }
    boolean seat(Player p, Entity e) { return ride != null && ride.isSeat(p, e); }
    void detach(Player p) { if (ride != null) ride.detach(p); }

    boolean breaker() { return breaker; }
    boolean supplied() { return valve == null || valve.open(); }

    void supply(boolean on) {
        if (valve == null) throw new IllegalArgumentException("No valve on " + bay);
        valve.set(on);
        ctrl.power(breaker && on);
        hall.world.playSound(Valve.visit(hall), Sound.BLOCK_CHAIN_PLACE, .8f, .5f);
        draw();
        plugin.saveStations();
        plugin.getLogger().info("VALVE E " + on);
    }

    void power(boolean on) {
        breaker = on;
        ctrl.power(on && supplied());
        hall.button(bay.x - 2, Bay.BASE + 1, 3, true, on);
        sound(Sound.BLOCK_LEVER_CLICK, .6f, on ? 1 : .7f);
        draw();
        plugin.saveStations();
        plugin.getLogger().info("POWER " + bay + " " + on);
    }

    Component call(int target) {
        var r = ctrl.request(target);
        String message = switch (r) {
            case ACCEPTED -> "已登记，门口请留空";
            case ALREADY -> "已登记";
            case HERE -> "已在本层";
            case QUEUED -> "已排队，到站后返回";
            case NO_POWER -> supplied() ? "已断电，请用东侧检修梯" : "已隔离，沿检修桥向东检查供油阀";
            case REOPENING -> "正在重新开门";
        };
        if (r == Controller.Reply.ACCEPTED) sound(Sound.BLOCK_STONE_BUTTON_CLICK_ON, .65f, 1);
        plugin.getLogger().info("CALL " + bay + " to=" + target + " " + r);
        return Component.text(bay + "  /  " + message, TextColor.color(ctrl.powered() ? Hall.GREEN : Hall.AMBER));
    }

    boolean control(Player p, int x, int y, int z) {
        if (valve != null && Valve.hit(x, y, z)) {
            supply(!supplied());
            p.sendActionBar(Component.text(supplied() ? "E  /  供油恢复" : "E  /  已隔离，禁止发车"));
            return true;
        }
        if (x == bay.x - 2 && y == Bay.BASE + 1 && z == 3) {
            power(!breaker);
            p.sendActionBar(Component.text(bay + (!breaker ? "   已断电" : supplied() ? "   已合闸" : "   已合闸，供油阀关闭")));
            return true;
        }
        for (int f = 0; f < 2; f++) {
            if (y != bay.threshold(f) + 1) continue;
            if (x == bay.x + 2 && z == 3) {
                p.sendActionBar(call(f));
                return true;
            }
            if (x == bay.x + 1 && z == -2) {
                if (ctrl.floor() == f && ctrl.phase() == OPEN && bay.inside(p.getX(), p.getZ())
                        && Math.abs(p.getY() - bay.feet(f)) < .1) {
                    p.sendActionBar(call(1 - f));
                } else p.sendActionBar(Component.text("请在轿厢内操作，等门完全开启"));
                return true;
            }
        }
        return false;
    }

    String status() {
        return String.format(Locale.ROOT, "%s phase=%s floor=%d power=%s gates=%s,%s pending=%s blocked=%s t=%d",
                bay, ctrl.phase(), ctrl.floor(), ctrl.powered(), gates[0].locked(), gates[1].locked(),
                ctrl.pending(), blocked(), ctrl.elapsed()) + " breaker=" + breaker
                + (valve == null ? "" : " valve=" + supplied() + " speed=" + ctrl.profile());
    }
}
