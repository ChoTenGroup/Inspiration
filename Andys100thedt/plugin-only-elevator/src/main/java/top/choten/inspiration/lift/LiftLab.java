package top.choten.inspiration.lift;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.EnumMap;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import net.kyori.adventure.text.Component;
import org.bukkit.GameRules;
import org.bukkit.World;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.EventPriority;
import org.bukkit.event.block.Action;
import org.bukkit.event.entity.EntityDismountEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerResourcePackStatusEvent;
import org.bukkit.event.player.PlayerTeleportEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.plugin.java.JavaPlugin;

public final class LiftLab extends JavaPlugin implements Listener {
    private World world;
    private PackHost packs;
    private Hall hall;
    private final EnumMap<Bay, Shaft> shafts = new EnumMap<>(Bay.class);

    @Override public void onEnable() {
        world = getServer().getWorlds().getFirst();
        if (!Boolean.getBoolean("liftlab.sandbox") || !"127.0.0.1".equals(getServer().getIp())
                || !"lift_lab".equals(world.getName()) || !Files.isRegularFile(Path.of(".lift-lab"))
                || !"26.2".equals(getServer().getMinecraftVersion())) {
            getLogger().severe("Refusing to build outside the dedicated 26.2 lab. Use python lab.py server.");
            getServer().getPluginManager().disablePlugin(this);
            return;
        }
        try {
            packs = new PackHost(this);
        } catch (IOException ex) {
            throw new IllegalStateException("Cannot bind 127.0.0.1:25673", ex);
        }
        world.setGameRule(GameRules.SPAWN_MOBS, false);
        world.setGameRule(GameRules.ADVANCE_TIME, false);
        world.setGameRule(GameRules.ADVANCE_WEATHER, false);
        world.setGameRule(GameRules.RESPAWN_RADIUS, 0);
        world.setGameRule(GameRules.IMMEDIATE_RESPAWN, true);
        world.setGameRule(GameRules.LOCATOR_BAR, false);
        world.setGameRule(GameRules.SHOW_ADVANCEMENT_MESSAGES, false);
        world.setTime(6000);
        world.setStorm(false);
        for (int x = -2; x <= 1; x++)
            for (int z = -1; z <= 0; z++) world.addPluginChunkTicket(x, z, this);
        world.addPluginChunkTicket(2, 0, this);
        hall = new Hall(world);
        hall.build();
        for (Bay b : Bay.values()) {
            shafts.put(b, new Shaft(this, hall, b, Math.clamp(getConfig().getInt(b + ".floor"), 0, 1),
                    getConfig().getBoolean(b + ".power", true)));
        }
        world.setSpawnLocation(hall.lobby());
        getServer().getPluginManager().registerEvents(this, this);
        Objects.requireNonNull(getCommand("lift")).setExecutor(this);
        getServer().getScheduler().runTaskTimer(this, () -> shafts.values().forEach(Shaft::tick), 1, 1);
        getLogger().info("LAB_READY version=" + getServer().getMinecraftVersion());
    }

    @Override public void onDisable() {
        if (packs != null) packs.close();
        shafts.values().forEach(Shaft::shutdown);
        if (!shafts.isEmpty()) saveStations();
        if (hall != null) hall.close();
        if (world != null) world.removePluginChunkTickets(this);
    }

    @EventHandler public void onJoin(PlayerJoinEvent event) {
        Player p = event.getPlayer();
        Ride.releaseModifiers(p);
        p.teleport(hall.lobby());
        p.sendMessage(Component.text("第三卷扬试验间  ·  /lift E 参观液压升降台  ·  /lift 查看路线与指令"));
        getLogger().info("JOIN " + p.getName() + " protocol=" + p.getProtocolVersion() + " brand=" + p.getClientBrandName());
    }

    @EventHandler public void onPack(PlayerResourcePackStatusEvent event) {
        getLogger().info("PACK " + event.getPlayer().getName() + " " + event.getStatus());
    }

    void saveStations() {
        for (Shaft s : shafts.values()) {
            getConfig().set(s.bay + ".floor", s.ctrl.floor());
            getConfig().set(s.bay + ".power", s.breaker());
            if (s.bay == Bay.E) getConfig().set("E.valve", s.supplied());
        }
        saveConfig();
    }

    @EventHandler public void onUse(PlayerInteractEvent event) {
        var block = event.getClickedBlock();
        if (block == null || block.getWorld() != world || event.getAction() != Action.RIGHT_CLICK_BLOCK) return;
        event.setCancelled(true);
        if (event.getHand() != EquipmentSlot.HAND) return;
        for (var s : shafts.values()) {
            if (s.control(event.getPlayer(), block.getX(), block.getY(), block.getZ())) return;
        }
    }

    @EventHandler public void onDismount(EntityDismountEvent event) {
        if (event.getEntity() instanceof Player p && event.isCancellable()) {
            for (var s : shafts.values()) if (s.seat(p, event.getDismounted())) {
                event.setCancelled(true);
                p.sendActionBar(Component.text("吊笼到站后自动松开  /lift exit 可紧急离开"));
            }
        }
    }

    private void detach(Player player) { shafts.values().forEach(s -> s.detach(player)); }
    @EventHandler public void onQuit(PlayerQuitEvent event) { detach(event.getPlayer()); }
    @EventHandler public void onDeath(PlayerDeathEvent event) { detach(event.getEntity()); }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onTeleport(PlayerTeleportEvent event) {
        var to = event.getTo();
        for (Shaft s : shafts.values()) {
            if (s.owns(event.getPlayer()) && (to.getWorld() != world || !s.bay.inside(to.getX(), to.getZ())
                    || to.getY() < 61 || to.getY() > 73)) s.detach(event.getPlayer());
        }
    }

    @Override public boolean onCommand(CommandSender sender, Command cmd, String label, String[] args) {
        String action = args.length == 0 ? "help" : args[0].toLowerCase(Locale.ROOT);
        Bay bay = Bay.parse(action);
        Player player = sender instanceof Player p ? p : null;
        if (action.equals("valve")) {
            if (args.length == 1 && player != null) {
                detach(player);
                player.teleport(Valve.visit(hall));
                return true;
            }
            if (args.length == 2 && List.of("open", "close").contains(args[1])) {
                Shaft e = shafts.get(Bay.E);
                e.supply(args[1].equals("open"));
                sender.sendMessage(Component.text(e.status()));
                return true;
            }
        }
        if (player != null && (action.equals("old") || action.equals("ladder"))) {
            detach(player);
            player.teleport(new org.bukkit.Location(world, action.equals("old") ? -25.5 : 20.5, 64, 6, 180, 0));
            return true;
        }
        if (player != null && (bay != null || action.equals("exit"))) {
            detach(player);
            player.teleport(bay == null ? hall.lobby() :
                    hall.visit(bay, args.length > 1 && args[1].equals("1") ? 1 : 0));
            return true;
        }
        if (action.equals("status")) {
            for (var s : shafts.values()) sender.sendMessage(Component.text("LAB " + s.status()));
            for (Player p : world.getPlayers()) sender.sendMessage(Component.text(String.format(Locale.ROOT,
                    "BODY %s x=%.5f y=%.5f z=%.5f hp=%.2f riding=%s gravity=%.8f ping=%d modified=%s",
                    p.getName(), p.getX(), p.getY(), p.getZ(), p.getHealth(), p.isInsideVehicle(),
                    Ride.gravity(p), p.getPing(), Ride.modified(p))));
            long live = world.getEntities().stream().filter(Entity::isValid)
                    .filter(e -> e.getScoreboardTags().contains(Scenery.TAG)).count();
            sender.sendMessage(Component.text("RUNTIME tagged=" + live + " scenery=" + hall.art.count()));
            return true;
        }
        if (action.equals("ride") && player != null && player.getWorld() == world) {
            for (var s : shafts.values()) if (s.bay.inside(player.getX(), player.getZ())
                    && s.ctrl.phase() == Controller.Phase.OPEN
                    && Math.abs(player.getY() - s.bay.feet(s.ctrl.floor())) < .1) {
                player.sendActionBar(s.call(1 - s.ctrl.floor()));
                return true;
            }
            sender.sendMessage(Component.text("请走上停稳的平台。"));
            return true;
        }
        if (args.length >= 2 && Bay.parse(args[1]) != null) {
            Shaft s = shafts.get(Bay.parse(args[1]));
            String value = args.length == 3 ? args[2] : "";
            if (action.equals("speed") && s.bay == Bay.E && List.of("normal", "slow", "pulse").contains(value)) {
                var profile = RamProfile.valueOf(value.toUpperCase(Locale.ROOT));
                if (s.ctrl.speed(profile)) {
                    sender.sendMessage(Component.text("E  /  " + profile.label));
                    getLogger().info("SPEED E " + profile);
                } else sender.sendMessage(Component.text("E  /  请等升降台停稳且没有待发呼叫后换挡"));
                return true;
            }
            if (action.equals("call") && List.of("0", "1").contains(value)) {
                sender.sendMessage(s.call(Integer.parseInt(value)));
                return true;
            }
            if (action.equals("power") && List.of("on", "off").contains(value)) {
                s.power(value.equals("on"));
                sender.sendMessage(Component.text(s.status()));
                return true;
            }
            if (action.equals("reset") && sender.isOp() && List.of("0", "1").contains(value)) {
                s.reset(Integer.parseInt(value), true);
                saveStations();
                sender.sendMessage(Component.text(s.status()));
                return true;
            }
        }
        sender.sendMessage(Component.text("第三卷扬试验间   ·   0 地坪   /   1 检修桥\n"
                + "A 封闭货梯    B 导轨吊笼    C 步进平台    D 悬浮平台    E 液压升降台\n"
                + "/lift A [0|1]   到梯口     /lift ride   在梯内发车\n"
                + "/lift call A 0   呼叫     /lift power A on|off   电源\n"
                + "/lift speed E normal|slow|pulse   常速、慢速、间歇上升\n"
                + "/lift old   西侧旧井    /lift ladder   东侧检修梯\n"
                + "/lift valve   供油阀    /lift exit   回大厅    /lift status   数据"));
        return true;
    }

    @Override public List<String> onTabComplete(CommandSender sender, Command cmd, String label, String[] args) {
        var options = switch (args.length) {
            case 1 -> List.of("A", "B", "C", "D", "E", "exit", "power", "call", "ride", "status", "speed", "old", "ladder", "valve");
            case 2 -> args[0].equalsIgnoreCase("valve") ? List.of("open", "close") :
                    args[0].equalsIgnoreCase("speed") ? List.of("E") :
                    Bay.parse(args[0]) == null ? List.of("A", "B", "C", "D", "E") : List.of("0", "1");
            case 3 -> args[0].equalsIgnoreCase("speed") ? List.of("normal", "slow", "pulse") :
                    args[0].equalsIgnoreCase("power") ? List.of("on", "off") : List.of("0", "1");
            default -> List.<String>of();
        };
        String partial = args[args.length - 1].toLowerCase(Locale.ROOT);
        return options.stream().filter(s -> s.toLowerCase(Locale.ROOT).startsWith(partial)).toList();
    }
}
