package top.choten.inspiration.gantry;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.logging.Level;
import net.kyori.adventure.text.Component;
import org.bukkit.Location;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.plugin.java.JavaPlugin;
import static top.choten.inspiration.gantry.Interlock.Phase.*;

public final class GantryLab extends JavaPlugin implements Listener {
    static final String TAG = "lift_gantry";
    private final Interlock lock = new Interlock();
    private World world;
    private Annex annex;
    private CableDrive drive;
    private List<Sequence.Frame> path;
    private String obstacle = "NONE";
    private int t;
    private StringBuilder trace;
    private String id;
    private boolean fault;

    @Override public void onEnable() {
        world = getServer().getWorlds().getFirst();
        if (!Boolean.getBoolean("liftlab.sandbox") || !"127.0.0.1".equals(getServer().getIp())
                || !"lift_lab".equals(world.getName()) || !Files.isRegularFile(Path.of(".lift-lab"))
                || !"26.2".equals(getServer().getMinecraftVersion())
                || !getServer().getPluginManager().isPluginEnabled("LiftLab")) {
            getLogger().severe("GantryLab requires the dedicated LiftLab sandbox.");
            getServer().getPluginManager().disablePlugin(this);
            return;
        }
        world.addPluginChunkTicket(3, 0, this);
        annex = new Annex(world);
        annex.build();
        drive = new CableDrive(world);
        drive.dock(false);
        annex.message("地坪    /    待命", false);
        getServer().getPluginManager().registerEvents(this, this);
        getServer().getScheduler().runTaskTimer(this, () -> {
            if (fault) return;
            try {
                tick();
            } catch (RuntimeException ex) {
                fault = true;
                getLogger().log(Level.SEVERE, "F emergency stop", ex);
                // Keep the crossing open when already accessible. Never move or trap a pedestrian.
                boolean keepHigh = annex.cross() || lock.high();
                for (var p : world.getPlayers()) if (inCar(p) && (!annex.cross() || p.getY() >= 66)) {
                    p.teleport(visit("0"));
                    p.sendMessage(Component.text("F 号停机检修，已返回地坪。"));
                }
                drive.dock(keepHigh);
                annex.show(drive.surface());
                annex.message("停机检修", true);
            }
        }, 1, 1);
        getLogger().info("GANTRY_READY");
    }

    private boolean inCar(Player p) {
        return p.getWorld() == world && p.getX() >= 54 && p.getX() < 57 && p.getZ() >= 5 && p.getZ() < 8;
    }

    private void bell() {
        world.playSound(new Location(world, 55.5, 67, 7.5), Sound.BLOCK_NOTE_BLOCK_BELL, .75f, .73f);
    }

    private int floor() { return lock.high() ? 1 : 0; }

    private void tick() {
        switch (lock.phase()) {
            case OPEN -> { }
            case WAIT, LOCK -> prepare();
            case MOVE -> move();
            case SETTLE -> {
                lock.settle();
                if (lock.phase() == OPEN) {
                    annex.setLanding(floor());
                    annex.message((lock.high() ? "检修桥" : "地坪") + "    /    待命", false);
                    bell();
                }
                sample(0, 0);
                if (lock.phase() == OPEN) saveTrace();
            }
        }
    }

    private void prepare() {
        var before = lock.phase();
        String now = annex.obstacle(lock.high());
        lock.sense(!now.equals("NONE"));
        if (!obstacle.equals(now)) {
            obstacle = now;
            getLogger().info("F_OBSTACLE " + now);
        }
        if (lock.phase() == WAIT) {
            if (before == LOCK) {
                annex.setLanding(floor());
                if (lock.high()) annex.crossing(true);
            }
            if (lock.high()) annex.closing(!obstacle.equals("NONE"));
            annex.message(switch (obstacle) {
                case "PASSAGE" -> "等待下方通道清空";
                case "DOOR" -> "请让开层门";
                default -> "即将关门";
            }, true);
        } else if (lock.phase() == LOCK && before == WAIT) {
            annex.setLanding(-1);
            annex.crossing(false);
            bell();
            getLogger().info("F_LOCK");
        } else if (lock.phase() == MOVE) {
            t = 0;
            id = "F-" + floor() + "-" + System.currentTimeMillis();
            trace = new StringBuilder("tick,phase,deck,base,reserve,shells,cross,landing,player,x,y,z,hp,riding,ping,forward\n");
            path = Sequence.journey(!lock.high());
            annex.message(lock.high() ? "正在下行" : "正在上行", true);
            getLogger().info("F_DEPART " + id);
        }
    }

    private void move() {
        var frame = path.get(t);
        drive.advance(frame);
        annex.show(drive.surface());
        if (t % 12 == 0 && t > 0) world.playSound(new Location(world, 55.5, drive.surface() + .6, 6.5),
                Sound.BLOCK_CHAIN_HIT, .31f, .66f);
        if (!annex.cross() && frame.canCross()) {
            if (!drive.clearBelow() || drive.surface() < 67) throw new IllegalStateException("Insufficient clearance");
            annex.crossing(true);
            world.playSound(new Location(world, 55.5, 65, 6.5), Sound.BLOCK_IRON_DOOR_OPEN, .62f, .85f);
            getLogger().info("F_CROSS tick=" + t + " y=" + drive.surface());
        }
        sample(frame.base(), frame.reserve());
        if (t == path.size()) {
            if (Math.abs(drive.surface() - (lock.high() ? 64 : 68.5)) > .001)
                throw new IllegalStateException("Support missed the landing");
            lock.dock();
            drive.dock(lock.high());
            annex.show(drive.surface());
        }
    }

    private void sample(int base, int reserve) {
        for (Player p : world.getPlayers()) {
            if (p.getX() < 48 || p.getX() > 63 || p.getZ() < 2 || p.getZ() > 15) continue;
            trace.append(String.format(Locale.ROOT, "%d,%s,%.6f,%d,%d,%d,%b,%d,%s,%.6f,%.6f,%.6f,%.2f,%b,%d,%b\n",
                    t, lock.phase(), drive.surface(), base, reserve, drive.count(), annex.cross(), annex.landing(),
                    p.getName(), p.getX(), p.getY(), p.getZ(), p.getHealth(), p.isInsideVehicle(), p.getPing(),
                    p.getCurrentInput().isForward()));
        }
        t++;
    }

    private void saveTrace() {
        try {
            var dir = getDataFolder().toPath().resolve("traces");
            Files.createDirectories(dir);
            Files.writeString(dir.resolve(id + ".csv"), trace);
        } catch (IOException e) {
            getLogger().log(Level.WARNING, "Unable to save F trace", e);
        }
        trace = null;
        getLogger().info("F_DOCK " + id + " floor=" + floor());
    }

    private String request(boolean high) {
        if (fault) return "停机检修";
        if (!lock.request(high)) return lock.phase() == OPEN ? "已在本层" : "已登记，请稍候";
        getLogger().info("F_REQUEST to=" + (high ? 1 : 0));
        return high ? "已登记上行" : "已登记下行，等下方通道清空后关门";
    }

    private String ride(Player p) {
        if (!inCar(p) || Math.abs(p.getY() - (lock.high() ? 68.5 : 64)) > .08) return "请站到已停靠的台面上";
        return request(!lock.high());
    }

    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = false)
    public void use(PlayerInteractEvent event) {
        var b = event.getClickedBlock();
        if (event.getHand() != EquipmentSlot.HAND || event.getAction() != Action.RIGHT_CLICK_BLOCK || b == null
                || b.getWorld() != world || (b.getY() != 65 && b.getY() != 70)) return;
        boolean inside = b.getX() == 55 && b.getZ() == 4;
        if (!inside && !(b.getX() == 57 && b.getZ() == 9)) return;
        event.setCancelled(true); // LiftLab also cancels ordinary block interaction in the lab.
        var p = event.getPlayer();
        p.sendActionBar(Component.text("F   /   " + (inside ? ride(p) : request(b.getY() == 70))));
    }

    private Location visit(String side) {
        return switch (side) {
            case "west" -> new Location(world, 50.2, 64, 6.5, -90, -8);
            case "east" -> new Location(world, 60.8, 64, 6.5, 90, -8);
            case "1" -> new Location(world, 55.5, 68.5, 11.55, 180, 0);
            default -> new Location(world, 55.5, 64, 12.35, 180, 0);
        };
    }

    @Override public boolean onCommand(CommandSender sender, Command cmd, String label, String[] args) {
        String arg = args.length == 0 ? "0" : args[0].toLowerCase(Locale.ROOT);
        if (arg.equals("status")) sender.sendMessage(Component.text("GANTRY phase=" + lock.phase()
                + " floor=" + floor() + " landing=" + annex.landing() + " cross=" + annex.cross()
                + " blocked=" + obstacle + " t=" + t + " deck=" + drive.surface()
                + " shells=" + drive.count() + " fault=" + fault));
        else if (arg.equals("call") && args.length == 2 && List.of("0", "1").contains(args[1]))
            sender.sendMessage(Component.text(request(args[1].equals("1"))));
        else if (arg.equals("ride") && sender instanceof Player p) sender.sendMessage(Component.text(ride(p)));
        else if (List.of("0", "1", "east", "west").contains(arg) && sender instanceof Player p) {
            p.teleport(visit(arg));
            p.sendMessage(Component.text("F 号悬吊台   /   里侧按钮发车   /   两侧格栅打开后可从台下横穿\n"
                    + "/gantry west   西廊     /gantry call 1   叫到楼上     /lift exit   返回大厅"));
        } else sender.sendMessage(Component.text("/gantry [0|1|west|east]   /gantry call 0|1   /gantry ride   /gantry status"));
        return true;
    }

    @Override public List<String> onTabComplete(CommandSender s, Command c, String label, String[] args) {
        if (args.length == 1) return List.of("0", "1", "west", "east", "call", "ride", "status");
        return args.length == 2 && "call".equals(args[0]) ? List.of("0", "1") : List.of();
    }

    @Override public void onDisable() {
        if (drive != null) drive.dock(false);
        if (annex != null) annex.close();
        if (world != null) world.removePluginChunkTickets(this);
    }
}
