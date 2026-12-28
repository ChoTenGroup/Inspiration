package top.choten.inspiration.multi;

import io.papermc.paper.event.player.PlayerFailMoveEvent;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.logging.Level;
import net.kyori.adventure.text.Component;
import org.bukkit.Location;
import org.bukkit.Material;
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
import org.bukkit.event.player.PlayerTeleportEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.plugin.java.JavaPlugin;
import static top.choten.inspiration.multi.MultiInterlock.Phase.*;

/** M occupies its own chunk. All three doors, the transverse passage and requests use one clock. */
public final class MultiStopLab extends JavaPlugin implements Listener {
    static final String TAG = "lift_multistop";
    private final boolean pulse = Boolean.getBoolean("liftlab.multiPulse");
    private final Sequence plan = new Sequence(Double.parseDouble(System.getProperty("liftlab.middle", "66.5")), pulse);
    private final MultiInterlock lock = new MultiInterlock(plan);
    private final DeckContact contact = new DeckContact();
    private World world;
    private Annex annex;
    private CableDrive drive;
    private int from, to, teleports;
    private String id, obstacle = "NONE", lastMessage = "";
    private StringBuilder trace, contacts;

    @Override public void onEnable() {
        world = getServer().getWorlds().getFirst();
        if (!Boolean.getBoolean("liftlab.sandbox") || !"127.0.0.1".equals(getServer().getIp())
                || !"lift_lab".equals(world.getName()) || !Files.isRegularFile(Path.of(".lift-lab"))
                || !"26.2".equals(getServer().getMinecraftVersion())
                || !getServer().getPluginManager().isPluginEnabled("LiftLab")) {
            getLogger().severe("MultiStopLab requires the dedicated LiftLab sandbox.");
            getServer().getPluginManager().disablePlugin(this);
            return;
        }
        world.addPluginChunkTicket(4, 0, this);
        annex = new Annex(world, plan.y(1));
        annex.build();
        drive = new CableDrive(world);
        drive.dock(64);
        getServer().getPluginManager().registerEvents(this, this);
        getServer().getScheduler().runTaskTimer(this, () -> {
            if (lock.phase() == FAULT) return;
            try { tick(); }
            catch (RuntimeException ex) { emergency(ex); }
        }, 1, 1);
        getLogger().info("MULTI_READY floors=64," + plan.y(1) + ",68.5 cutoff=" + plan.deadline(0) + ","
                + plan.deadline(2) + " pulse=" + pulse);
    }

    private boolean inCar(Player p) {
        return p.getWorld() == world && p.getX() >= 70 && p.getX() < 73 && p.getZ() >= 5 && p.getZ() < 8;
    }

    private static boolean inRoom(Location at) {
        return at.getX() >= 64 && at.getX() < 80 && at.getZ() >= 2 && at.getZ() < 16;
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onTeleport(PlayerTeleportEvent event) {
        if (trace != null && event.getFrom().getWorld() == world && inRoom(event.getFrom())) {
            teleports++;
            getLogger().info("MULTI_TELEPORT " + event.getPlayer().getName() + " cause=" + event.getCause());
        }
    }

    /**
     * When two tops rise together, a vanilla step onto the neighbouring shell can be
     * classified as a new collision. Accept only ordinary steps on this measured row.
     * Never change the requested coordinates, the player's velocity or any block collision.
     */
    @EventHandler(priority = EventPriority.HIGH)
    public void surfaceContact(PlayerFailMoveEvent e) {
        if (lock.phase() != MOVE || trace == null || e.isAllowed()) return;
        var a = e.getFrom();
        var b = e.getTo();
        if (a.getWorld() != world || b.getWorld() != world || !inRoom(a)) return;
        boolean matched = to > from && e.getFailReason() == PlayerFailMoveEvent.FailReason.CLIPPED_INTO_BLOCK
                && contact.fits(a.getX(), a.getY(), a.getZ(), b.getX(), b.getY(), b.getZ())
                && drive.touchesOnlySurface(e.getPlayer(), b);
        if (matched) e.setAllowed(true);
        contacts.append(String.format(Locale.ROOT, "%d,%s,%s,%b,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f\n",
                lock.elapsed(), e.getPlayer().getName(), e.getFailReason(), matched,
                a.getX(), a.getY(), a.getZ(), b.getX(), b.getY(), b.getZ(), contact.oldest(), contact.latest()));
    }

    private void emergency(RuntimeException ex) {
        getLogger().log(Level.SEVERE, "MULTI emergency stop", ex);
        boolean passage = annex.cross();
        lock.stop();
        int i = 0;
        for (var p : world.getPlayers()) if (inCar(p) && (!passage || p.getY() >= 66)) {
            p.teleport(visit("0").add((i % 3) - 1, 0, (i / 3) * .79));
            p.sendMessage(Component.text("三站升降台停机检修，已返回地坪。"));
            i++;
        }
        saveTrace(false);
        drive.dock(passage ? 68.5 : plan.y(lock.floor()));
        annex.show(drive.surface());
        // Keep an already-open passage clear, including while installing the fixed landing.
        if (!passage) annex.doors(-1);
        annex.message("停机检修", true);
    }

    private void tick() {
        switch (lock.phase()) {
            case WAIT, LOCK -> prepare();
            case MOVE -> move();
            case LEVEL -> {
                lock.settle();
                if (lock.doorsOpen()) {
                    annex.doors(lock.floor());
                    bell();
                }
                sample(null);
                if (lock.doorsOpen()) saveTrace(true);
            }
            default -> { }
        }
        String state = switch (lock.phase()) {
            case OPEN -> label(lock.floor()) + "   /   待命";
            case WAIT -> !obstacle.equals("NONE") ?
                    (obstacle.equals("PASSAGE") ? "等待通道清空" : "请让开层门") :
                    label(lock.floor()) + "   →   " + lock.destination() + "   /   " + ((lock.remaining() + 19) / 20) + " s";
            case LOCK -> "已闭锁   /   检查门口";
            case MOVE -> (lock.destination() > from ? "↑   " : "↓   ") + label(lock.destination());
            case LEVEL -> "平层中";
            case FAULT -> "停机检修";
        };
        if (!state.equals(lastMessage)) {
            annex.message(state, lock.phase() != OPEN);
            lastMessage = state;
        }
    }

    private void bell() {
        world.playSound(new Location(world, 71.5, drive.surface() + .6, 7.5), Sound.BLOCK_NOTE_BLOCK_BELL, .7f, .81f);
    }

    private String label(int floor) {
        return switch (floor) {
            case 0 -> "0  地坪";
            case 1 -> "1  西廊";
            case 2 -> "2  检修桥";
            default -> throw new IllegalArgumentException("Invalid landing " + floor);
        };
    }

    private void prepare() {
        var before = lock.phase();
        String now = annex.obstacle(lock.floor());
        lock.sense(!now.equals("NONE"));
        if (!obstacle.equals(now)) {
            obstacle = now;
            getLogger().info("MULTI_OBSTACLE " + now);
        }
        if (lock.phase() == WAIT) {
            if (before == LOCK) annex.doors(lock.floor());
            if (lock.floor() == 2) annex.closing(!obstacle.equals("NONE"));
        } else if (lock.phase() == LOCK && before == WAIT) {
            annex.doors(-1);
            bell();
            getLogger().info("MULTI_LOCK from=" + lock.floor());
        } else if (lock.phase() == MOVE) {
            from = lock.floor();
            to = lock.destination();
            teleports = 0;
            contact.reset();
            contacts = new StringBuilder("elapsed,player,reason,matched,x,y,z,to_x,to_y,to_z,oldest,latest\n");
            id = "M-" + from + to + "-" + System.currentTimeMillis();
            trace = new StringBuilder("tick,phase,from,to,deck,raw,cap,base,reserve,shells,cross,landing,"
                    + "teleports,player,x,y,z,hp,ping,riding,forward\n");
            getLogger().info("MULTI_DEPART " + id + " from=" + from + " to=" + to);
        }
    }

    private void move() {
        var frame = lock.frame();
        drive.advance(frame);
        contact.sample(drive.surface());
        annex.show(drive.surface());
        int t = lock.elapsed();
        if (t > 0 && t % 12 == 0)
            world.playSound(new Location(world, 71.5, drive.surface() + .5, 6.5), Sound.BLOCK_CHAIN_HIT, .3f, .7f);
        if (!annex.cross() && to == 2 && frame.base() >= 66 && drive.surface() >= 67) {
            if (!drive.clearBelow()) throw new IllegalStateException("Insufficient clearance");
            annex.crossing(true);
            getLogger().info("MULTI_CROSS tick=" + t + " y=" + drive.surface());
        }
        sample(frame);
        lock.advance();
        if (lock.phase() == LEVEL) {
            if (Math.abs(drive.surface() - plan.y(to)) > .001) throw new IllegalStateException("Missed landing");
            drive.dock(plan.y(to));
            annex.show(drive.surface());
        }
    }

    private void sample(Sequence.Frame frame) {
        int tick = frame == null ? lock.elapsed() - 1 : lock.elapsed();
        String shared = String.format(Locale.ROOT, "%d,%s,%d,%d,%.6f,%.6f,%.1f,%d,%d,%d,%b,%d,%d,",
                tick, lock.phase(), from, to, drive.surface(), drive.raw(), frame == null ? 0 : frame.cap(),
                frame == null ? 0 : frame.base(), frame == null ? 0 : frame.reserve(), drive.count(),
                annex.cross(), annex.landing(), teleports);
        boolean any = false;
        for (Player p : world.getPlayers()) {
            if (!inRoom(p.getLocation())) continue;
            trace.append(shared).append(String.format(Locale.ROOT, "%s,%.6f,%.6f,%.6f,%.2f,%d,%b,%b\n",
                    p.getName(), p.getX(), p.getY(), p.getZ(), p.getHealth(), p.getPing(), p.isInsideVehicle(),
                    p.getCurrentInput().isForward()));
            any = true;
        }
        if (!any) trace.append(shared).append(",,,,,,,\n");
    }

    private void saveTrace(boolean complete) {
        if (trace == null) return;
        String name = id + (complete ? "" : "-aborted");
        try {
            var dir = getDataFolder().toPath().resolve("traces");
            Files.createDirectories(dir);
            Files.writeString(dir.resolve(name + ".csv"), trace);
            var log = getDataFolder().toPath().resolve("contacts");
            Files.createDirectories(log);
            Files.writeString(log.resolve(name + ".csv"), contacts);
        } catch (IOException e) { getLogger().log(Level.WARNING, "Unable to save route trace", e); }
        trace = null;
        contacts = null;
        getLogger().info((complete ? "MULTI_DOCK " : "MULTI_ABORT ") + name + " floor=" + lock.floor()
                + " y=" + drive.surface() + " teleports=" + teleports);
    }

    private String request(int target) {
        var reply = lock.request(target);
        if (reply == MultiInterlock.Reply.REOPENED) annex.doors(lock.floor());
        if (reply == MultiInterlock.Reply.INSERTED && lock.phase() == MOVE) to = target;
        getLogger().info("MULTI_REQUEST to=" + target + " " + reply + " phase=" + lock.phase() +
                " t=" + lock.elapsed() + " next=" + lock.destination() + " queue=" + lock.queued());
        return switch (reply) {
            case ACCEPTED -> "已登记前往 " + label(target);
            case INSERTED -> "先停西廊，再继续原行程";
            case QUEUED -> "已排队   /   " + label(target);
            case ALREADY -> "已登记，请稍候";
            case REOPENED -> "重新开门";
            case HERE -> "已在本层";
            case FAULT -> "停机检修";
            case INVALID -> "楼层需为 0、1 或 2";
        };
    }

    private String ride(Player p, int target) {
        if (!lock.doorsOpen() || !inCar(p) || Math.abs(p.getY() - plan.y(lock.floor())) > .08)
            return "请站到已停靠的台面上";
        return request(target);
    }

    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = false)
    public void use(PlayerInteractEvent event) {
        var b = event.getClickedBlock();
        if (event.getHand() != EquipmentSlot.HAND || event.getAction() != Action.RIGHT_CLICK_BLOCK || b == null
                || b.getWorld() != world || b.getType() != Material.STONE_BUTTON) return;
        int x = b.getX(), y = b.getY(), z = b.getZ();
        Player p = event.getPlayer();
        String answer;
        int stop = switch (y) { case 65 -> 0; case 68 -> 1; case 70 -> 2; default -> -1; };
        if (stop == -1) return;
        if (z == 4 && (x == 70 || x == 72)) {
            int target = x == 70 ? (stop == 0 ? 1 : 0) : (stop == 2 ? 1 : 2);
            getLogger().info("MULTI_BUTTON car=" + stop + " x=" + x + " to=" + target);
            answer = stop == lock.floor() ? ride(p, target) : "请选择本层按钮";
        } else if (stop == 1 ? (z == 4 && x == 68) : (z == 9 && x == 73)) {
            getLogger().info("MULTI_BUTTON hall=" + stop + " x=" + x + " to=" + stop);
            answer = request(stop);
        } else return;
        event.setCancelled(true);
        p.sendActionBar(Component.text("M    /    " + answer));
    }

    private Location visit(String where) {
        return switch (where) {
            case "1" -> new Location(world, 66.2, 66.5, 6.5, -90, -5);
            case "2" -> new Location(world, 71.5, 68.5, 11.55, 180, 0);
            case "west" -> new Location(world, 65.8, 64, 6.5, -90, 0);
            case "east" -> new Location(world, 77.5, 64, 6.5, 90, -10);
            default -> new Location(world, 71.5, 64, 12.35, 180, -4);
        };
    }

    @Override public boolean onCommand(CommandSender sender, Command cmd, String label, String[] args) {
        String arg = args.length == 0 ? "0" : args[0].toLowerCase(Locale.ROOT);
        if (arg.equals("status")) sender.sendMessage(Component.text("MULTI phase=" + lock.phase()
                + " floor=" + lock.floor() + " destination=" + lock.destination() + " landing=" + annex.landing()
                + " middle=" + plan.y(1) + " cross=" + annex.cross() + " blocked=" + obstacle
                + " t=" + lock.elapsed() + " deck=" + drive.surface() + " raw=" + drive.raw()
                + " shells=" + drive.count() + " queue=" + lock.queued().toString().replace(" ", "")
                + " remaining=" + lock.remaining() + " insert=" + lock.canInsert() + " pulse=" + pulse
                + " fault=" + (lock.phase() == FAULT)));
        else if (arg.equals("call") && args.length == 2 && args[1].matches("[012]"))
            sender.sendMessage(Component.text(request(Integer.parseInt(args[1]))));
        else if (arg.equals("ride") && sender instanceof Player p && (args.length == 1 ||
                args.length == 2 && args[1].matches("[012]"))) {
            int target = args.length == 2 ? Integer.parseInt(args[1]) : (lock.floor() == 2 ? 0 : 2);
            sender.sendMessage(Component.text(ride(p, target)));
        } else if (List.of("0", "1", "2", "west", "east").contains(arg) && sender instanceof Player p) {
            p.teleport(visit(arg));
            p.sendMessage(Component.text("M   /   0 地坪 Y64    1 西廊 Y" + plan.y(1) + "    2 检修桥 Y68.5\n"
                    + "门边呼梯，台内选站    /multilift ride 1    /lift exit"));
        } else sender.sendMessage(Component.text("/multilift [0|1|2|west|east]   /multilift call 0|1|2   /multilift ride [0|1|2]   /multilift status"));
        return true;
    }

    @Override public List<String> onTabComplete(CommandSender sender, Command c, String label, String[] args) {
        if (args.length == 1) return List.of("0", "1", "2", "west", "east", "call", "ride", "status");
        return args.length == 2 && List.of("call", "ride").contains(args[0]) ? List.of("0", "1", "2") : List.of();
    }

    @Override public void onDisable() {
        saveTrace(false);
        if (drive != null) drive.dock(64);
        if (annex != null) annex.close();
        if (world != null) world.removePluginChunkTickets(this);
    }
}
