"""Optional Observer keyboard trials and real-world screenshots. Separate from stock verification."""
from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import subprocess
import time

import lab
from observer import DIR, args_for_observer, attached, send
from delay import delayed
from rig import Paper, RESULTS, SPEEDS, check, saved_stations, log, samples

NAME = "LiftObserver"


def save_inputs(label):
    # Only the test harness' own key and recording times. Never archive a game log.
    records = (DIR / "console.log").read_text(encoding="utf8", errors="replace").splitlines()
    ticks = [line.partition("OBSERVER tick=")[2] for line in records if "OBSERVER tick=" in line]
    (RESULTS / f"{label}-input.txt").write_text("\n".join(ticks) + "\n", encoding="utf8", newline="\n")


def wait_file(path, previous=0, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.is_file() and path.stat().st_mtime_ns > previous and path.stat().st_size:
            time.sleep(.12)
            return path
        time.sleep(.04)
    raise TimeoutError(str(path))


def press(command, pause=.18):
    send(command)
    time.sleep(pause)


def move(key, ticks):
    press(f"key {key} {ticks}", ticks * .05 + .49)


def stage(server, position):
    server.send(f"tp {NAME} {position}")
    time.sleep(.45)


def snap(name, pause=.2):
    time.sleep(pause)
    path = DIR / "screenshots" / (name + ".png")
    before = path.stat().st_mtime_ns if path.exists() else 0
    send("shot " + name)
    return wait_file(path, before)


def pose(p):
    row = p.status()[NAME]
    return {k: float(row[k]) for k in ("x", "y", "z", "hp")}


def aim_inside(p, floor, x=26.5):
    pos = pose(p)
    dx, dz = x - pos["x"], -1.88 - pos["z"]
    dy = 65.5 + 5 * floor - (pos["y"] + 1.62)
    yaw = math.degrees(math.atan2(-dx, dz))
    pitch = math.degrees(math.atan2(-dy, math.hypot(dx, dz)))
    press(f"look {yaw:.3f} {pitch:.3f}")


def button_trip(p, result, bay, floor, label, action=None, speed="NORMAL"):
    client = DIR / (label + ".csv")
    before = client.stat().st_mtime_ns if client.exists() else 0
    press(f"record {label} {samples(bay, floor, speed)+44}")
    n = len(p.lines)
    send("use")
    p.wait(f"CALL {bay} to={1-floor} ACCEPTED", n, 3)
    p.wait(f"DEPART {bay}-{floor}-", n, 4)
    if action:
        action()
    path, _ = p.arrived(bay, 1 - floor, n)
    with path.open(encoding="utf8") as f:
        rr = list(csv.DictReader(f))
    with wait_file(client, before).open() as f:
        cc = list(csv.DictReader(f))
    check(len(rr) == samples(bay, floor, speed) and set(r["player"] for r in rr) == {NAME}, label)
    check(all(r["speed"] == speed for r in rr), "Unexpected speed")
    rec = dict(trace=path.name, client=client.name, end=pose(p),
               keys={k: sum(r[k] == "true" for r in rr)
                     for k in ("forward", "left", "right", "back", "jump", "sneak")},
               max_client_vy=max(float(r["vy"]) for r in cc),
               mounted_samples=sum(r["passenger"] == "true" for r in cc),
               tp=int(rr[-1]["teleports"]), impulses=int(rr[-1]["impulses"]))
    result[label] = rec
    log(f"{label}: {rec}")
    return rec


def inputs(p, result):
    stage(p, "23.5 64 5.5 180 4.5")
    n = len(p.lines)
    press("use", .38)
    p.wait("POWER E false", n, 2)
    send("use")
    p.wait("POWER E true", n, 2)
    result["lever"] = True
    stage(p, "27.5 68.5 5.5 180 -9")
    n = len(p.lines)
    send("use")
    p.arrived("E", 1, n)
    stage(p, "27.5 64 5.5 180 2.85")
    n = len(p.lines)
    send("use")
    p.arrived("E", 0, n)
    result["exterior_buttons"] = True

    # Walk in, press the recessed control, move across the rising floor, walk out and back in.
    stage(p, "25.5 64 5.5 180 0")
    move("forward", 23)
    position = result["walk_in"] = pose(p)
    check(-.2 < position["z"] < 1.25 and position["y"] == 64, position)
    aim_inside(p, 0)

    def sidestep():
        time.sleep(.64)
        # A single tap can be almost entirely in airborne ticks. Keep making
        # short taps until we have actually moved, staying inside the 3x3 deck.
        for attempt in range(1, 6):
            press("key right 3", .43)
            result["e_taps"] = attempt
            if pose(p)["x"] > position["x"] + .2:
                break
        send("key jump 4")

    up = button_trip(p, result, "E", 0, "e_walk", sidestep)
    check(up["tp"] == up["impulses"] == up["mounted_samples"] == 0, up)
    check(up["end"]["y"] == 68.5 and up["end"]["x"] > 25.7 and up["keys"]["right"] > 0, up)
    press("look 0 0")
    move("forward", 23)
    out = result["upper_exit"] = pose(p)
    check(out["y"] == 68.5 and out["z"] > 4, out)
    press("look 180 0")
    move("forward", 23)
    aim_inside(p, 1)

    def off():
        time.sleep(1.70)
        send("key left 18")

    down = button_trip(p, result, "E", 1, "e_step_off", off)
    check(down["end"]["x"] < 23.9 and down["end"]["y"] == 64, down)
    check(down["keys"]["left"] > 0 and down["tp"] == down["impulses"] == 0, down)

    # No passenger was on the platform at dispatch. Walk on after the mechanism has started.
    stage(p, "23.55 64 .5 -90 0")
    client = DIR / "e_late.csv"
    before = client.stat().st_mtime_ns if client.exists() else 0
    press("record e_late 130")
    n = p.send("lift call E 1")
    i = p.wait("DEPART E-0-", n)
    check("people=0" in p.lines[i], p.lines[i])
    press("key forward 10", .60)
    result["e_late_forward"] = 10
    # A rising shell can interrupt movement when only the toes overlap the deck.
    # Take another step if the centre of the body is still outside the platform.
    for _ in range(3):
        if pose(p)["x"] > 24.1:
            break
        press("key forward 6", .4)
        result["e_late_forward"] += 6
    p.arrived("E", 1, n)
    late = result["e_late"] = pose(p)
    log(f"Late boarding: {late}")
    with wait_file(client, before).open() as f:
        cc = list(csv.DictReader(f))
    check(late["y"] == 68.5 and 24 < late["x"] < 27 and late["hp"] == 20, late)
    check(all(r["passenger"] == "false" for r in cc), "Unexpected mount")
    stage(p, "25.5 64 5.5 180 0")
    move("forward", 19)
    gate = result["closed_gate"] = pose(p)
    check(3.29 <= gate["z"] <= 3.31 and gate["y"] == 64, gate)

    # Enter a sealed car, move away from its centre and face the shutter. A transfer
    # should change only the floor elevation. Compare adjacent local samples too.
    stage(p, "-14.5 64 .5 -157.4 2.65")

    def face_door():
        press("look 13.5 -7")
        send("key right 3")

    cabin = button_trip(p, result, "A", 0, "a_door", face_door)
    check(cabin["tp"] == 1 and cabin["end"]["y"] == 69 and cabin["end"]["x"] < -14.7, cabin)
    with (DIR / cabin["client"]).open(encoding="utf8") as f:
        frames = list(csv.DictReader(f))
    change = [(a, b) for a, b in zip(frames, frames[1:]) if float(b["y"]) - float(a["y"]) > 4.9]
    check(len(change) == 1, change)
    before, after = change[0]
    cabin["change"] = {k: [float(before[k]), float(after[k])] for k in ("x", "y", "z", "yaw", "pitch")}
    check(all(abs(a - b) < .001 for k, (a, b) in cabin["change"].items() if k != "y"), cabin)
    check(abs(float(after["yaw"]) - 13.5) < .01 and abs(float(after["pitch"]) + 7) < .01, cabin)

    stage(p, "-4.5 64 .5 -157.4 2.65")

    def unseat():
        time.sleep(.55)
        press("key shift 15")
        send("key left 6")

    harness = button_trip(p, result, "B", 0, "b_shift", unseat)
    check(harness["mounted_samples"] >= 60 and harness["end"]["y"] == 68.5, harness)
    stage(p, "5.5 64 .5 -157.4 2.65")

    def jump():
        time.sleep(.65)
        send("key jump 21")

    stepping = button_trip(p, result, "C", 0, "c_jump", jump)
    check(stepping["keys"]["jump"] > 0 and stepping["end"]["y"] == 68.5, stepping)
    stage(p, "15.5 64 .5 -157.4 2.65")
    glide = button_trip(p, result, "D", 0, "d_jump", jump)
    check(glide["end"]["y"] == 68.5 and p.status()[NAME]["modified"] == "false", glide)


def motion(p, result, speed):
    p.speed(speed)
    for floor in (0, 1):
        if floor == 0:
            stage(p, "25.5 64 .5 -157.4 2.65")
        else:
            aim_inside(p, 1)
        label = ("stationary" if speed == "NORMAL" else speed.lower()) + str(result["rtt"]) + ("up" if floor == 0 else "down")
        checktrip = button_trip(p, result, "E", floor, label, speed=speed)
        check(checktrip["tp"] == checktrip["impulses"] == checktrip["mounted_samples"] == 0, checktrip)
        check(checktrip["end"]["y"] == (68.5 if floor == 0 else 64), checktrip)
        with (DIR / (label + ".csv")).open() as f:
            rows = list(csv.DictReader(f))
        airborne = [r for r in rows if 64.005 < float(r["e_deck"]) < 68.495]
        check(len(airborne) > 45, f"Too few samples for {label}")
        for k in ("e_deck", "e_shell"):
            gaps = sorted(abs(float(r["y"]) - float(r[k])) for r in airborne if math.isfinite(float(r[k])))
            check(len(gaps) > 40, f"Missing support in {label}")
            checktrip[k] = {"samples": len(gaps), "max": round(max(gaps), 6),
                            "p95": round(gaps[math.ceil(len(gaps)*.95)-1], 6)}
            log(f"{label} local {k}: {checktrip[k]}")


def taps(p, result, held=False):
    """Short taps just after departure, or longer steps and jumps across the whole stroke."""
    result["trials"] = []
    start = 24.6 if held else 25.5
    z = .5 if held else .539
    phases = (.32, .40, .53, .62, .74, .825)

    def tap():
        if held:
            # Aim square across the platform. Start walking 18 ticks before each target jump.
            press("look 180 0", delay)
            press("key right 8", .91)
        else:
            time.sleep(delay)
            press("key right 3", .43)
        send("key jump 4")

    # Alternate the order so the same setting isn't always measured first.
    order = ("IDLE", *SPEEDS)
    for i, phase in enumerate(phases):
        first = i % len(order)
        for speed in order[first:] + order[:first]:
            p.reset("E")
            if speed != "IDLE":
                p.speed(speed)
            delay = .64
            if held and speed != "IDLE":
                delay = round(((samples("E", 0, speed) - 13) * phase - 18) / 20, 4)
            stage(p, f"{start} 64 {z} -157.4 2.65")
            aim_inside(p, 0)
            label = ("held" if held else "tap") + f"_{speed.lower()}_{i}"
            if speed == "IDLE":
                client = DIR / (label + ".csv")
                before = client.stat().st_mtime_ns if client.exists() else 0
                press(f"record {label} 80")
                tap()
                wait_file(client, before, timeout=8)
                rec = dict(client=client.name, end=pose(p))
            else:
                rec = button_trip(p, {}, "E", 0, label, tap, speed)
                check(rec["tp"] == rec["impulses"] == 0, rec)
                check(rec["keys"]["right"] > 0 and rec["keys"]["jump"] > 0, rec)
            with (DIR / rec["client"]).open() as f:
                cc = list(csv.DictReader(f))
            check(all(r["passenger"] == "false" for r in cc), rec)
            check(abs(float(cc[0]["x"]) - start) < .001 and abs(float(cc[0]["y"]) - 64) < .001, cc[0])
            max_vy = max(float(r["vy"]) for r in cc)
            rec.update(speed=speed, max_client_vy=max_vy, jump_response=max_vy > .20,
                       delta_x=round(rec["end"]["x"] - start, 5), index=i, initial_delay=delay)
            result["trials"].append(rec)
            log(f"{label}: delta_x={rec['delta_x']:.4f}, max_vy={max_vy:.4f}, end={rec['end']}")
            # A settled vanilla collision can leave micrometre-scale offsets (e.g. 68.500007).
            goal = 64 if speed == "IDLE" else 68.5
            check(rec["end"]["hp"] == 20 and abs(rec["end"]["y"] - goal) < .00005, rec)
            check(cc[-1]["ground"] == "true" and abs(float(cc[-1]["y"]) - goal) < .00005, cc[-1])


def routes(p, result):
    for name, x in (("east", 20.5), ("west", -25.5)):
        stage(p, f"{x} 64 5.5 180 0")
        move("forward", 80)
        top = result[name + "_top"] = pose(p)
        log(f"{name} top: {top}")
        check(top["y"] == 69, top)
        move("right", 5 if name == "east" else 14)
        move("back", 19 if name == "east" else 29)
        step = result[name + "_walkway"] = pose(p)
        log(f"{name} walkway: {step}")
        check(step["y"] == (68.5 if name == "east" else 69) and step["z"] > 3.6, step)
    stage(p, "25.5 68.5 4.5 -90 0")
    move("forward", 42)
    end = result["pipe_room"] = pose(p)
    check(34 < end["x"] < 35 and end["y"] == 68.5, end)
    press("look -90 -6.2")
    n = len(p.lines)
    press("use", .65)
    p.wait("VALVE E false", n, 3)
    p.send("lift power E off", "lift power E on", "lift call E 1")
    p.wait("CALL E to=1 NO_POWER", n)
    state = result["isolated"] = p.status()["E"]
    check(state["power"] == state["valve"] == "false" and state["breaker"] == "true", state)
    press("use", .7)
    p.wait("VALVE E true", n, 3)
    check(p.status()["E"]["power"] == "true", "Pressure was not restored")
    log(f"Walk-through to valve and isolation passed: {end}")


def photos(p, result, burst, film=False):
    p.reset()
    press("hud off")
    shots = {}
    views = (
        ("hall", "-8.5 64 11 -117 -11"),
        ("hallwide", "-19.5 64 10.5 -124 -7"),
        ("bank", "15.5 64 8.7 180 -8"),
        ("eastlow", "20.8 64 -3.5 -48 -11"),
        ("eastside", "19.2 64 -3.4 -55 -14"),
        ("eupper", "23.5 68.5 5.5 -139 -4"),
        ("oldshaft", "-27.6 64 8.2 -156 -12"),
        ("oldside", "-23.1 64 -3.8 27 -18"),
        ("oldcage", "-25.5 67 2.4 -157 -19"),
        ("hoist", "-7.1 64 7.6 -153 -13"),
        ("sealed", "-14.5 64 6.7 180 -8"),
        ("sidebay", "10.5 64 -4.5 44 -10"),
        ("oldtop", "-22.5 69 1.5 90 18"),
        ("inside", "25.5 64 .5 -157.4 2.65"),
        ("catwalk", "28.5 68.5 5.5 91 -2"),
        ("service", "26.5 68.5 4.9 -93 -7"),
        ("valve", "34.5 68.5 4.5 -90 -5"),
        ("oil", "34.1 68.5 3 -66 -5"),
    )
    for name, pos in (() if film else views):
        stage(p, pos)
        shots[name] = snap(name).name
    stage(p, "19.35 64 -3.55 -55 -14")
    batch = "view_" + str(int(time.time()))
    if burst:
        press(f"burst {batch}u 146", .13)
    n = p.send("lift call E 1")
    p.wait("DEPART E-0-", n)
    if not film:
        shots["eastmoving"] = snap("eastmoving", 1.41).name
    p.arrived("E", 1, n)
    if not film:
        shots["easthigh"] = snap("easthigh").name
    if burst:
        time.sleep(1.4)
        press(f"burst {batch}d 182", .13)
        n = p.send("lift call E 0")
        p.arrived("E", 0, n)
        time.sleep(1.8)
        result["captured"] = encode(batch, film)
    result["screenshots"] = shots


def encode(batch, film, output=None, lengths=(146, 182)):
    # Preserve timing. A missed tick repeats the preceding real frame. No generated in-betweens.
    files = DIR / "frames"
    target = output or RESULTS / ("e-trip-540.mp4" if film else "e-trip.mp4")
    width, height = (960, 540) if film else (1280, 720)
    frames = {leg: sorted(files.glob(f"{batch}{leg}_*.rgba")) for leg in ("u", "d")}
    check(all(frames.values()), "No Observer frames captured")
    with subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
                           "-s", f"{width}x{height}", "-pix_fmt", "rgba", "-r", "20", "-i", "-", "-an", "-c:v",
                           "libx264", "-crf", "17", "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags",
                           "+faststart", str(target)], stdin=subprocess.PIPE) as proc:
        for (leg, paths), length in zip(frames.items(), lengths, strict=True):
            buf = paths[0].read_bytes()
            for i in range(length):
                src = files / f"{batch}{leg}_{i:03}.rgba"
                if src.exists():
                    buf = src.read_bytes()
                check(len(buf) == width * height * 4, "Observer frame size changed")
                proc.stdin.write(buf)
        proc.stdin.close()
        check(proc.wait() == 0, "Frame conversion failed")
    for group in frames.values():
        for f in group:
            f.unlink()
    log(f"Captured real frames {len(frames['u'])}/{len(frames['d'])} in {target}")
    return {leg: len(paths) for leg, paths in frames.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", choices=("inputs", "routes", "photos", "film", "motion", "taps", "held", "all"), default="all")
    ap.add_argument("--rtt", type=int, default=0, help="Extra local round-trip delay for --only motion")
    ap.add_argument("--burst", action="store_true")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    args = ap.parse_args()
    if args.only == "film":
        args.burst = True
    if args.burst and not shutil.which("ffmpeg"):
        ap.error("Install ffmpeg or omit --burst.")
    if args.rtt and args.only != "motion":
        ap.error("Use --only motion with --rtt")
    lab.prepare()
    if not args.skip_build:
        lab.build(args.offline)
    lab.deploy()
    observer = args_for_observer(width=960, height=540) if args.only == "film" else args_for_observer(lagged=bool(args.rtt))
    result = {"method": "Observer test JVM", "plugin_sha256": lab.digest(lab.PLUGIN), "passed": False, "rtt": args.rtt}
    label = "walk-" + args.only + (f"-{args.rtt}ms" if args.rtt else "")
    with saved_stations(), delayed(args.rtt), Paper(label) as p:
        try:
            with attached(p, observer):
                p.reset()
                if args.only in ("all", "photos", "film"):
                    photos(p, result, args.burst, args.only == "film")
                    p.reset()
                if args.only in ("all", "routes"):
                    routes(p, result)
                if args.only in ("all", "motion"):
                    for speed in SPEEDS:
                        motion(p, result, speed)
                    p.speed("NORMAL")
                if args.only in ("all", "inputs"):
                    inputs(p, result)
                if args.only in ("taps", "held"):
                    taps(p, result, held=args.only == "held")
        finally:
            (RESULTS / f"{label}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
            save_inputs(label)
    result["passed"] = True
    (RESULTS / f"{label}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    log(f"PASS Observer {args.only}")


if __name__ == "__main__":
    main()
