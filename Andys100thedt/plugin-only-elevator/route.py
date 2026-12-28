"""Walk a complete maintenance route with the test driver and collect one stock passenger."""
from __future__ import annotations

import argparse
import csv
import json
import math
import time

import lab
from observer import DIR, args_for_observer, attached, send
from rig import Paper, RESULTS, check, log, saved_stations
from verify import analyze, join, landing
from walk import NAME, move, pose, press, save_inputs, snap, wait_file


class Camera:
    """Keep normal test timings separate from a second, slower take for the walking tour."""

    def __init__(self, server, film):
        self.server = server
        self.film = film
        self.yaw = 180.0
        self.pitch = -9.0

    def turn(self, yaw, pitch, pause=.18):
        if self.film:
            arc = max(abs(math.remainder(yaw - self.yaw, 360)), abs(pitch - self.pitch))
            ticks = max(2, round(arc / 6))
            press(f"pan {yaw:.3f} {pitch:.3f} {ticks}", ticks / 20 + .19)
            self.yaw, self.pitch = yaw, pitch
        else:
            press(f"look {yaw:.3f} {pitch:.3f}", pause)

    def aim(self, x, y, z):
        loc = pose(self.server)
        dx, dz = x - loc["x"], z - loc["z"]
        dy = y - loc["y"] - 1.62
        self.turn(math.degrees(math.atan2(-dx, dz)), math.degrees(math.atan2(-dy, math.hypot(dx, dz))))

    def operate(self, target, expected):
        self.aim(*target)
        if self.film:
            time.sleep(.65)
        n = len(self.server.lines)
        send("use")
        self.server.wait(expected, n, 3)
        return n

    def chapter(self, name):
        if self.film:
            send("slate " + name)


def walk_to(camera, x, z):
    """Steer on the flat by sight. Stop on a blocked route instead of correcting the position."""
    p = camera.server
    previous = math.inf
    for _ in range(8):
        loc = pose(p)
        dx, dz = x - loc["x"], z - loc["z"]
        dist = math.hypot(dx, dz)
        if dist < .16:
            return
        check(dist < previous - .025, f"Path blocked before {x}, {z}: {loc}")
        previous = dist
        camera.turn(math.degrees(math.atan2(-dx, dz)), 0, .14)
        move("forward", min(75, max(1, round(dist / .216))))
    raise AssertionError(f"Missed {x}, {z} at {pose(p)}")


def continuity(rows):
    # Report actual movement per elapsed client tick, not frame rate.
    def delta(a, b):
        ticks = int(b["client_tick"]) - int(a["client_tick"])
        check(ticks > 0, "Observer clock")
        return [math.hypot(float(a["x"])-float(b["x"]), float(a["z"])-float(b["z"])) / ticks,
                abs(float(a["y"])-float(b["y"])) / ticks, ticks]

    check(len(rows) >= 800 and all(r["passenger"] == "false" for r in rows), "Route recording missing")
    horizontal, vertical, interval = map(max, zip(*(delta(a, b) for a, b in zip(rows, rows[1:]))))
    check(horizontal < .36 and vertical < .6, (horizontal, vertical, interval))
    return dict(samples=len(rows), ticks=int(rows[-1]["client_tick"])-int(rows[0]["client_tick"]),
                max_horizontal=round(horizontal, 6), max_vertical=round(vertical, 6), longest_step=interval)


def tour(p, report, film=False):
    camera = Camera(p, film)
    batch = "tour_" + str(int(time.time())) if film else "circuit"
    path = DIR / (batch + ".csv")
    before = path.stat().st_mtime_ns if path.exists() else 0
    stops = report["stops"] = {}

    def mark(name, y):
        loc = stops[name] = pose(p)
        check(loc["y"] == y and loc["hp"] == 20, loc)
        log(f"{name}: {loc}")

    press("hud off")
    press(f"record {batch} 4800")
    if film:
        report["batch"] = batch
        press(f"burst {batch} 3200")
        camera.chapter("lobby")
        time.sleep(2)
    mark("lobby", 64)
    walk_to(camera, -25.5, 10)
    camera.chapter("shaft")
    walk_to(camera, -25.5, 5.5)
    mark("old_shaft", 64)
    camera.turn(180, -13)
    if film:
        move("forward", 47)
        mark("on_car", 67)
        camera.chapter("car")
        camera.turn(127, 37)
        time.sleep(1.05)
        camera.turn(180, -14)
        move("forward", 37)
    else:
        move("forward", 80)
    mark("above_car", 69)
    camera.chapter("top")
    walk_to(camera, -22.5, -.5)
    walk_to(camera, -22.5, 4.9)
    mark("west_walkway", 69)
    camera.chapter("bridge")
    if film:
        walk_to(camera, 5.5, 5.1)
        camera.chapter("stations")
        camera.turn(180, -6)
        time.sleep(1.2)
    walk_to(camera, 27.5, 5.15)
    mark("isolated", 68.5)
    hall_button = (27.5, 70.5, 3.11)
    camera.chapter("call")
    camera.operate(hall_button, "CALL E to=1 NO_POWER")
    camera.chapter("isolated")
    if film:
        camera.aim(25.5, 70.5, 3)
        time.sleep(1.4)
    state = p.status()["E"]
    check(state["floor"] == "0" and state["pending"] == state["valve"] == "false", state)
    camera.chapter("wall")
    walk_to(camera, 34.55, 4.5)
    mark("valve_room", 68.5)
    camera.operate((38, 70.5, 4.5), "VALVE E true")
    camera.chapter("valve")
    time.sleep(1.8 if film else .65)

    walk_to(camera, 27.5, 5.15)
    camera.chapter("recall")
    n = camera.operate(hall_button, "CALL E to=1 ACCEPTED")
    camera.chapter("ascent")
    camera.aim(25.5, 70, 2.5)
    up, _ = p.arrived("E", 1, n)
    status = p.status()
    landing(status, "E", 1, ["LiftTest1"])
    report["up"] = analyze(up, status, ["LiftTest1"], "SLOW")
    mark("pickup", 68.5)
    camera.chapter("pickup")
    walk_to(camera, 26.17, 5)
    walk_to(camera, 26.17, .5)
    mark("boarded", 68.5)
    camera.aim(24.83, 69.85, .5)
    if film:
        time.sleep(1.35)
    else:
        snap("circuit_passenger")

    camera.chapter("inside")
    n = camera.operate((26.5, 70.5, -1.88), "CALL E to=0 ACCEPTED")
    camera.chapter("descent")
    if film:
        camera.turn(-57, 14)
        time.sleep(4.5)
    camera.turn(1, -2)
    down, _ = p.arrived("E", 0, n)
    status = p.status()
    names = ("LiftTest1", NAME)
    landing(status, "E", 0, names)
    report["down"] = analyze(down, status, names, "SLOW")
    mark("delivered", 64)
    camera.chapter("exit")
    walk_to(camera, 26.17, 5.5)
    mark("through_lower_gate", 64)
    walk_to(camera, .5, 11.5)
    mark("return", 64)
    check(abs(stops["return"]["x"] - .5) < .16 and abs(stops["return"]["z"] - 11.5) < .16, stops)
    if film:
        camera.chapter("home")
        camera.turn(180, -9)
        time.sleep(2)
        press("cut", .55)
    press("finish")
    with wait_file(path, before).open() as source:
        report["movement"] = continuity(list(csv.DictReader(source)))
    log(f"Continuous route: {report['movement']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--film", action="store_true", help="Record a separate continuous first-person tour")
    args = parser.parse_args()
    label = "tour" if args.film else "route"
    if args.film:
        from tour_movie import encode, prepare
        prepare()
    lab.prepare()
    if not args.skip_build:
        lab.build(args.offline)
    lab.deploy()
    observer = args_for_observer(width=960, height=540)
    result = dict(plugin_sha256=lab.digest(lab.PLUGIN), passed=False,
                  method="No operator placement after joining. Test driver walks. Stock passenger waits on E.")
    try:
        with saved_stations(), Paper(label) as p:
            p.reset()
            p.speed("SLOW")
            p.send("lift valve close")
            result["passenger"] = join(p, 1, True, size=(640, 360))
            p.send("tp LiftTest1 24.83 64 .5 -90 0")
            with attached(p, observer):
                tour(p, result, args.film)
            save_inputs(label)
        if args.film:
            encode(result)
        result["passed"] = True
        log("PASS west shaft, bridge, failed call, valve, stock rider, shared descent, lobby.")
    finally:
        (RESULTS / (label + ".json")).write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
