import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.world.entity.Display;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.monster.Shulker;

/**
 * Optional instrumented TEST client. Separate entry point. No client classes are patched.
 * Supplies vanilla key states, asks the vanilla renderer for screenshots and reads local samples.
 * No coordinates/velocity changes, network handlers or custom packets. The server doesn't know this class.
 */
public final class Observer {
    private static final Path QUEUE = Path.of("observer.in");
    private static final Map<KeyMapping, Integer> keys = new LinkedHashMap<>();
    private static int lastTick = Integer.MIN_VALUE;
    private static int remaining;
    private static String batch;
    private static boolean observeMulti;
    private static StringBuilder log;
    private static String capture;
    private static int until;
    private static int first;
    private static int panStart, panEnd;
    private static float yawStart, pitchStart, yawChange, pitchChange;

    public static void main(String[] args) throws IOException {
        Files.deleteIfExists(QUEUE);
        Thread.ofPlatform().daemon(true).name("lift-observer").start(Observer::loop);
        net.minecraft.client.main.Main.main(args);
    }

    private static void loop() {
        while (true) {
            try {
                Thread.sleep(3);
                Minecraft mc = Minecraft.getInstance();
                if (mc == null) continue;
                String line = null;
                if (Files.isRegularFile(QUEUE)) {
                    line = Files.readString(QUEUE).trim();
                    Files.delete(QUEUE);
                }
                String command = line;
                var done = new CompletableFuture<Void>();
                mc.execute(() -> {
                    try {
                        if (command != null) command(mc, command);
                        sample(mc);
                        done.complete(null);
                    } catch (Throwable ex) {
                        done.completeExceptionally(ex);
                    }
                });
                done.join();
            } catch (Exception ex) {
                System.err.println("OBSERVER_FAIL " + ex);
            }
        }
    }

    private static void sample(Minecraft mc) throws IOException {
        var p = mc.player;
        if (p == null || p.tickCount == lastTick) return;
        lastTick = p.tickCount;
        if (panEnd != 0) {
            double t = Math.clamp((double) (lastTick - panStart) / (panEnd - panStart), 0, 1);
            float s = (float) (t * t * (3 - 2 * t));
            p.setYRot(yawStart + yawChange * s);
            p.setXRot(pitchStart + pitchChange * s);
            if (lastTick >= panEnd) panEnd = 0;
        }
        keys.entrySet().removeIf(e -> {
            boolean active = e.getValue() > lastTick;
            e.getKey().setDown(active);
            return !active;
        });
        if (remaining > 0) {
            double deck = Double.NEGATIVE_INFINITY, shell = Double.NEGATIVE_INFINITY, cargo = Double.NaN;
            double mDeck = Double.NaN, mShell = Double.NEGATIVE_INFINITY;
            double remote1 = Double.NaN, remote2 = Double.NaN;
            if (mc.level != null) for (var other : mc.level.players()) {
                switch (other.getGameProfile().name()) {
                    case "LiftTest1" -> remote1 = other.getY();
                    case "LiftTest2" -> remote2 = other.getY();
                }
            }
            if (mc.level != null) for (var e : mc.level.entitiesForRendering()) {
                // The centre column of M contains one deck display and up to two support rows.
                if (observeMulti && Math.abs(e.getX() - 71.5) < .01 && Math.abs(e.getZ() - 6.5) < .01) {
                    if (e instanceof Display.ItemDisplay) mDeck = e.getY() + .245;
                    if (e instanceof Shulker) mShell = Math.max(mShell, e.getBoundingBox().maxY);
                }
                if (e instanceof ItemEntity && Math.abs(e.getX() - 24.59) < .25
                        && Math.abs(e.getZ() - 1.31) < .25) cargo = e.getY();
                if (Math.abs(e.getX() - 25.5) > .01 || Math.abs(e.getZ() - .5) > .01) continue;
                if (e instanceof Display.ItemDisplay) deck = Math.max(deck, e.getY() + .245);
                if (e instanceof Shulker) shell = Math.max(shell, e.getBoundingBox().maxY);
            }
            log.append(String.format(Locale.ROOT,
                    "%d,%.6f,%.6f,%.6f,%.6f,%s,%s,%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.4f,%.4f", lastTick,
                    p.getX(), p.getY(), p.getZ(), p.getDeltaMovement().y, p.onGround(), p.isPassenger(), mc.getFps(),
                    Double.isFinite(deck) ? deck : Double.NaN,
                    Double.isFinite(shell) ? shell : Double.NaN, cargo, remote1, remote2, p.getYRot(), p.getXRot()));
            if (observeMulti) log.append(String.format(Locale.ROOT, ",%.6f,%.6f", mDeck,
                    Double.isFinite(mShell) ? mShell : Double.NaN));
            log.append(System.lineSeparator());
            if (--remaining == 0) finishRecording();
        }
        if (capture != null && lastTick >= first) {
            int frame = lastTick - first;
            if (frame < until) {
                String file = capture + "_" + String.format(Locale.ROOT, "%03d", frame) + ".rgba";
                Screenshot.takeScreenshot(mc.gameRenderer.mainRenderTarget(), bitmap -> {
                    try (bitmap; FileChannel out = FileChannel.open(Path.of("frames", file),
                            StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
                        var pixels = bitmap.getPixelBytes();
                        while (pixels.hasRemaining()) out.write(pixels);
                    } catch (IOException ex) {
                        System.err.println("OBSERVER_FAIL frame " + ex);
                    }
                });
            } else {
                System.out.println("OBSERVER burst done " + capture);
                capture = null;
            }
        }
    }

    private static void finishRecording() throws IOException {
        if (log == null) return;
        Files.writeString(Path.of(batch + ".csv"), log);
        System.out.println("OBSERVER saved " + batch + ".csv");
        remaining = 0;
        log = null;
    }

    private static void shoot(Minecraft mc, String base) {
        Screenshot.grab(mc.gameDirectory, base + ".png", mc.gameRenderer.mainRenderTarget(), 1,
                message -> System.out.println("OBSERVER shot " + message.getString()));
    }

    private static String name(String value) {
        if (!value.matches("[a-z0-9_-]{1,48}")) throw new IllegalArgumentException("Use a short label");
        return value;
    }

    private static void command(Minecraft mc, String line) throws IOException {
        var args = line.split(" +");
        if (args[0].equals("stop")) {
            finishRecording();
            mc.stop();
            return;
        }
        if (mc.player == null) throw new IllegalStateException("Not joined");
        var opt = mc.options;
        switch (args[0]) {
            case "shot" -> shoot(mc, name(args[1]));
            case "burst" -> {
                Files.createDirectories(Path.of("frames"));
                capture = name(args[1]);
                first = mc.player.tickCount + 1;
                until = Math.clamp(Integer.parseInt(args[2]), 1, 3200);
            }
            case "cut" -> capture = null;
            case "slate" -> name(args[1]); // timestamp in the input log, no interaction
            case "hud" -> {
                if (mc.gui.hud.isHidden() == args[1].equals("on")) mc.gui.hud.toggle();
            }
            case "record" -> {
                batch = name(args[1]);
                observeMulti = batch.startsWith("pickup_") || batch.startsWith("shortcut_") || batch.startsWith("m_");
                log = new StringBuilder("client_tick,x,y,z,vy,ground,passenger,fps,e_deck,e_shell,e_cargo,remote1,remote2,yaw,pitch");
                if (observeMulti) log.append(",m_deck,m_shell");
                log.append('\n');
                remaining = Math.clamp(Integer.parseInt(args[2]), 1, 4800);
            }
            case "finish" -> finishRecording();
            case "use" -> KeyMapping.click(opt.keyUse.getDefaultKey());
            case "look" -> {
                // Only the camera angles. No changes to position or physics.
                panEnd = 0;
                mc.player.setYRot(Float.parseFloat(args[1]));
                mc.player.setXRot(Float.parseFloat(args[2]));
            }
            case "pan" -> {
                yawStart = mc.player.getYRot();
                pitchStart = mc.player.getXRot();
                yawChange = (float) Math.IEEEremainder(Float.parseFloat(args[1]) - yawStart, 360);
                pitchChange = Float.parseFloat(args[2]) - pitchStart;
                panStart = mc.player.tickCount;
                panEnd = panStart + Math.clamp(Integer.parseInt(args[3]), 1, 60);
            }
            case "key" -> {
                KeyMapping key = switch (args[1]) {
                    case "forward" -> opt.keyUp;
                    case "back" -> opt.keyDown;
                    case "left" -> opt.keyLeft;
                    case "right" -> opt.keyRight;
                    case "jump" -> opt.keyJump;
                    case "shift" -> opt.keyShift;
                    default -> throw new IllegalArgumentException("Key");
                };
                key.setDown(true);
                keys.put(key, mc.player.tickCount + Math.clamp(Integer.parseInt(args[2]), 1, 80));
            }
            default -> throw new IllegalArgumentException("Unknown observer command");
        }
        System.out.println("OBSERVER tick=" + mc.player.tickCount + " " + line);
    }
}
