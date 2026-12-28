package top.choten.inspiration.lift;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import org.bukkit.Location;
import org.bukkit.entity.Player;

/** The sample is the server's observation after issuing that tick's commands, never a rendered frame. */
final class Trace {
    final String id;
    final int from;
    final Bay bay;
    private final LiftLab plugin;
    private final RamProfile profile;
    private final StringBuilder rows = new StringBuilder(
            "bay,from,tick,player,deck,x,y,z,vy,ground,mounted,fall,health,ping,forward,left,right,back,jump,sneak,teleports,impulses,gravity,ram,cargo,speed,backing\n");
    private final Path file;

    Trace(LiftLab plugin, Bay bay, int from, RamProfile profile) {
        this.profile = profile;
        this.plugin = plugin;
        this.from = from;
        this.bay = bay;
        id = bay + "-" + from + "-" + System.currentTimeMillis();
        file = plugin.getDataFolder().toPath().resolve("traces").resolve(id + ".csv");
    }

    @SuppressWarnings("deprecation") // Observed vanilla onGround bit. Never used to grant access.
    void sample(Player p, int tick, double deck, int teleports, int impulses, Hydraulic ram) {
        Location l = p.getLocation();
        var keys = p.getCurrentInput();
        rows.append(String.format(Locale.ROOT,
                "%s,%d,%d,%s,%.6f,%.6f,%.6f,%.6f,%.6f,%b,%b,%.3f,%.2f,%d,%b,%b,%b,%b,%b,%b,%d,%d,%.8f,%.6f,%.6f,%s,%s%n",
                bay, from, tick, p.getName(), deck, l.getX(), l.getY(), l.getZ(), p.getVelocity().getY(),
                p.isOnGround(), p.isInsideVehicle(), p.getFallDistance(), p.getHealth(), p.getPing(),
                keys.isForward(), keys.isLeft(), keys.isRight(), keys.isBackward(), keys.isJump(), keys.isSneak(),
                teleports, impulses, Ride.gravity(p), ram == null ? Double.NaN : ram.top(),
                ram == null ? Double.NaN : ram.cargoY(), profile, ram == null ? "" : ram.backing()));
    }

    void finish(String reason) {
        try {
            Files.createDirectories(file.getParent());
            Files.writeString(file, rows, StandardCharsets.UTF_8);
            plugin.getLogger().info("TRACE " + id + " " + reason);
        } catch (IOException e) {
            plugin.getLogger().warning("Unable to save trip trace: " + e.getMessage());
        }
    }
}
