"""Run the optional F annex with three unmodified 26.2 clients, two riders and one interlock tester."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import re
import time

import lab
import vanilla
from delay import delayed
from rig import Paper, RESULTS, check, log, saved_stations
from tools.gantry_checks import audit
from verify import body, join

F_TRACES = lab.RUN / "plugins/GantryLab/traces"
RIDERS = ("LiftTest1", "LiftTest2")
WALKER = "LiftTest4"


def status(server, *, fault=False):
    n = server.send("gantry status")
    line = server.lines[server.wait("GANTRY phase=", n, 3)].split("GANTRY ", 1)[1]
    result = dict(text.split("=", 1) for text in line.split())
    check(result["fault"] == str(fault).lower(), result)
    return result


def compare_air(server, docked=False):
    # Compare every cell with air above the room. Query only, never change the passage.
    zone = "54 64 5 56 67 7" if docked else "53 64 5 57 65 7"
    mark = "F_clear_36" if docked else "F_clear_30"
    start = server.send(f"execute if blocks {zone} 49 75 5 all run say {mark}")
    server.wait(mark, start, 2)


def docked(server, n, target, riders=RIDERS):
    idx = server.wait("F_DOCK ", n, 18)
    line = server.lines[idx]
    trip = re.search(r"F_DOCK (F-[01]-\d+) floor=([01])", line)
    check(trip and int(trip[2]) == target, line)
    name = trip[1] + ".csv"
    marks = server.lines[n:idx]
    start = next(i for i, v in enumerate(marks) if "F_DEPART" in v)
    check(any("F_LOCK" in v for v in marks[:start]), "No lock")
    check(not any("Teleported " in v for v in marks[start:]), "Unexpected movement")
    state = status(server)
    check(state["phase"] == "OPEN" and state["shells"] == "0" and
          state["floor"] == state["landing"] == str(target) and state["cross"] == str(bool(target)).lower(), state)
    if target:
        compare_air(server, True)
    players = server.status()
    for person in riders:
        body(players[person], 64 + 4.5 * target)
    result = audit((F_TRACES / name).read_bytes(), name, riders)
    log(f"{name} open, {len(riders)} aboard, Y{state['deck']}")
    return result


def hold(server, start, reason, person=None):
    server.wait("F_OBSTACLE " + reason, start, 4)
    checks = []
    for _ in range(4):
        time.sleep(.53)
        state = status(server)
        check(state["phase"] == "WAIT" and state["blocked"] == reason and state["shells"] == "0"
              and state["cross"] == "true" and state["landing"] == "1" and float(state["deck"]) == 68.5, state)
        bodies = server.status()
        for rider in RIDERS:
            body(bodies[rider], 68.5)
        if person:
            body(bodies[person], 68.5 if reason == "DOOR" else 64)
        checks.append(dict(state=state, pedestrian=bodies[person] if person else None))
    check(not any("F_DEPART" in line for line in server.lines[start:]), "Premature start")
    return checks


def obstruct(server, report, case):
    # All passenger positions stay untouched. Place the third stock avatar or one marked item only at a stop.
    places = {"edge": "52.80 64 6.50", "centre": "55.5 64 6.5", "door": "55.50 68.5 8.5"}
    if case in places:
        server.send(f"tp {WALKER} {places[case]} 0 0")
        time.sleep(.65)
        n = server.send("gantry call 0")
        report["holds"][case] = hold(server, n, "DOOR" if case == "door" else "PASSAGE", WALKER)
        server.send(f"tp {WALKER} 50.2 64 6.5 -90 -10")
    else:
        tag = f"gantry_blocker_{time.time_ns()}"
        item = ('summon minecraft:item 55.5 64.01 6.5 {Item:{id:"minecraft:brick",count:1},Tags:["' +
                tag + '"],PickupDelay:32767s,Motion:[0.0d,0.0d,0.0d]}')
        try:
            if case == "late":
                n = server.send("gantry call 0")
                i = server.wait("F_LOCK", n, 3)
                server.send(item)
            else:
                i = server.send(item)
                n = server.send("gantry call 0")
            server.wait("Summoned new Brick", i, 3)
            report["holds"][case] = hold(server, n, "PASSAGE")
        finally:
            server.send(f"minecraft:kill @e[type=minecraft:item,tag={tag},limit=1]")
    server.wait("F_OBSTACLE NONE", n, 3)
    log(f"Held and released: {case}")
    return n


def stock(p, report):
    for i in (1, 2, 4):
        report["clients"].append(join(p, i, i != 2, lagged=i == 2, size=(640, 360)))
    p.send(f"tp {WALKER} 50.2 64 6.5 -90 -10")
    for cycle, case in enumerate(("edge", "centre", "door", "item", "late", "free")):
        sites = [(55.0, 6.0), (56.0, 7.0)] if cycle < 4 else [(54.5, 5.5), (56.5, 7.5)]
        if cycle % 2:
            sites.reverse()
        if cycle:
            # Avoid swapping into a position still occupied by the other client's interpolated body.
            p.send("tp LiftTest1 51.5 64 10.5 180 0", "tp LiftTest2 59.5 64 10.5 180 0")
            time.sleep(.85)
        # Stage separately so the other avatar's approach never crosses a newly staged player.
        commands = [f"tp {player} {x} 64 {z} 90 0" for player, (x, z) in zip(RIDERS, sites, strict=True)]
        for command in reversed(commands):
            p.send(command)
            time.sleep(.8)
        s = p.status()
        if any(tuple(float(s[name][k]) for k in ("x", "z")) != pos
               for name, pos in zip(RIDERS, sites, strict=True)):
            log("Rechecking both positions before the request")
            p.send(*commands)
            time.sleep(.9)
            s = p.status()
        for name, pos in zip(RIDERS, sites, strict=True):
            body(s[name], 64)
            check(tuple(float(s[name][k]) for k in ("x", "z")) == pos, s[name])
        n = p.send("gantry call 1")
        p.wait("F_CROSS tick=126 y=67.0", n, 14)
        compare_air(p)
        report["trips"].append(docked(p, n, 1))
        n = p.send("gantry call 0") if case == "free" else obstruct(p, report, case)
        report["trips"].append(docked(p, n, 0))
        check(sum("F_LOCK" in line for line in p.lines[n:]) == (2 if case == "late" else 1), case)


def run(label, action, *, offline=False, skip_build=False):
    lab.prepare()
    if not skip_build:
        lab.build(offline)
    lab.deploy()
    report = dict(time_utc=datetime.now(timezone.utc).isoformat(), plugin_sha256=lab.digest(lab.PLUGIN),
                  gantry_sha256=lab.digest(lab.GANTRY), pack_sha1=lab.digest(lab.PACK, "sha1"),
                  client_sha1=vanilla.CLIENT, client2_delay_ms=250, passed=False, clients=[], trips=[], holds={})
    try:
        with saved_stations(), delayed(250), Paper(label, gantry=True) as server:
            action(server, report)
        check(not any("F emergency stop" in line or "ERROR]:" in line for line in server.lines), "See Paper log")
        report["passed"] = True
        log(f"PASS {label}: {len(report['trips'])} crossings by hoist")
    finally:
        (RESULTS / f"{label}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    options = parser.parse_args()
    run("gantry", stock, **vars(options))
