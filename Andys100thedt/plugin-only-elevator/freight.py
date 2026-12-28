"""One uninterrupted stock-client shift with four riders and a single loose, collectible delivery."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import re
import time

import lab
import vanilla
from delay import delayed
from rig import Paper, RESULTS, SPEEDS, check, feet, log, saved_stations
from verify import analyze, join, landing

# Slot 3 is the interactive visitor. The experiment has its own four identities.
CORNERS = {1: (24.6, -.4), 2: (26.4, -.4), 4: (24.6, 1.4), 5: (26.4, 1.4)}
NAMES = [f"LiftTest{slot}" for slot in CORNERS]
PROFILES = [s for s in SPEEDS * 2 for _ in range(2)] + ["SLOW"]
ITEM_PREFIX = "Barrel has the following entity data: "


def inspect(p, entity, tag, report, leg):
    """Query the item's ID, age, coordinates and contents. These commands do not change the world."""
    start = p.send(*(f"data get entity {entity} {field}" for field in ("UUID", "Age", "Pos", "Item")))
    state = p.status()
    replies = [line.split(ITEM_PREFIX, 1)[1] for line in p.lines[start:] if ITEM_PREFIX in line]
    check(len(replies) == 4, f"Missing shipment on leg {leg}: {replies}")
    uid, age, location, stack = replies
    check(re.fullmatch(r"\[I; -?\d+, -?\d+, -?\d+, -?\d+\]", uid), uid)
    check(uid == report.setdefault("entity", uid), "Shipment replaced")
    check(f'lift_freight: "{tag}"' in stack and 'id: "minecraft:barrel"' in stack and "count: 3" in stack, stack)
    x, y, z = [float(v.removesuffix("d")) for v in location[1:-1].split(", ")]
    check(x == 25.5 and z == .5 and 63.999 < y < 68.501, location)
    age = int(age.removesuffix("s"))
    history = report["samples"]
    check(not history or age > history[-1]["age"], f"Non-monotone age {age}")
    bay = state["E"]
    history.append(dict(leg=leg, tick=int(bay["t"]), phase=bay["phase"], age=age, y=y))
    for slot, (xx, zz) in CORNERS.items():
        rider = state[f"LiftTest{slot}"]
        check(float(rider["x"]) == xx and float(rider["z"]) == zz, rider)
        check(rider["modified"] == rider["riding"] == "false" and float(rider["hp"]) == 20, rider)
    if bay["phase"] == "OPEN":
        check(y == feet("E", int(bay["floor"])), location)
    return state


def ride(p, report, entity, tag, i, speed):
    target = 1 - (i % 2)
    if target or speed != report["trips"][-1]["speed"]:
        p.speed(speed)
    n = p.send(f"lift call E {target}")
    departure = p.wait(f"DEPART E-{1-target}-", n)
    check(f"people=4 speed={speed}" in p.lines[departure], "Four passengers required")
    cutoff = time.monotonic() + 20
    first = len(report["samples"])
    while time.monotonic() < cutoff:
        state = inspect(p, entity, tag, report, i + 1)
        if state["E"]["phase"] == "OPEN":
            break
        if state["E"]["phase"] == "RUN":
            check(state["E"]["gates"] == "true,true", "Door unlocked during travel")
        time.sleep(.31)
    else:
        raise TimeoutError("No landing")
    landing(state, "E", target, NAMES)
    trace, _ = p.arrived("E", target, n)
    trial = analyze(trace, state, NAMES, speed)
    points = report["samples"][first:]
    check(len(points) >= 10 and any(65 < r["y"] < 68 for r in points), "No in-flight item sample")
    check(points[-1]["y"] == feet("E", target), "Item not at destination")
    report["trips"].append(trial)
    log(f"{i+1:2d} {speed:6s} arrival Y{points[-1]['y']:.1f}, item age {points[-1]['age']} ticks")


def shift(p, report):
    p.reset()
    for slot in CORNERS:
        report["clients"].append(join(p, slot, slot != 4, lagged=(slot == 2), size=(480, 270)))
    p.send(*(f"tp LiftTest{slot} {x} 64 {z} 180 0" for slot, (x, z) in CORNERS.items()))
    time.sleep(1.3)
    landing(p.status(), "E", 0, NAMES)
    tag = report["tag"] = f"lift_freight_{time.time_ns()}"
    entity = f"@e[type=minecraft:item,tag={tag},limit=1]"
    props = 'lift_freight:"' + tag + '"'
    nbt = ('{Item:{id:"minecraft:barrel",count:3,components:{"minecraft:custom_data":{' + props +
           '}}},Tags:["' + tag + '"],PickupDelay:32767s,Motion:[0.0d,0.0d,0.0d]}')
    try:
        n = p.send(f"summon minecraft:item 25.5 64.01 .5 {nbt}")
        p.wait("Summoned new Barrel", n, 3)
        time.sleep(.6)
        inspect(p, entity, tag, report, 0)
        # From now until final arrival: no resets, teleports, mount/velocity instructions or item edits.
        for i, speed in enumerate(PROFILES):
            ride(p, report, entity, tag, i, speed)
        check(not any("Teleported " in line for line in p.lines[n:]), "Unexpected staging")
        n = p.send(f"data merge entity {entity} {{PickupDelay:0s}}")
        p.wait("Modified entity data of Barrel", n, 3)
        time.sleep(.8)
        m = p.send(*(f"data get entity {name} Inventory" for name in NAMES))
        landing(p.status(), "E", 1, NAMES)
        received = [name for name in NAMES if any(f"{name} has the following entity data:" in s and
                    tag in s and 'id: "minecraft:barrel"' in s and "count: 3" in s for s in p.lines[m:])]
        check(len(received) == 1, f"Expected a single delivery: {p.lines[m:]}")
        report["recipient"] = received[0]
        log(f"All three barrels in {received[0]}'s inventory on the bridge.")
    finally:
        if p.process.poll() is None:
            # Only this run's unique test shipment. Never clear an ordinary inventory item.
            match = "minecraft:barrel[minecraft:custom_data~{" + props + "}]"
            p.send(f"execute if entity {entity} run minecraft:kill {entity}",
                   *(f"execute if items entity {name} container.* {match} run minecraft:clear {name} {match} 3"
                     for name in NAMES))
            p.status()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    opts = parser.parse_args()
    lab.prepare()
    if not opts.skip_build:
        lab.build(opts.offline)
    lab.deploy()
    report = dict(time_utc=datetime.now(timezone.utc).isoformat(), plugin_sha256=lab.digest(lab.PLUGIN),
                  pack_sha1=lab.digest(lab.PACK, "sha1"), client_sha1=vanilla.CLIENT, client2_delay_ms=250,
                  passed=False, clients=[], trips=[], samples=[])
    try:
        with saved_stations(), delayed(250), Paper("freight") as p:
            shift(p, report)
        report["passed"] = True
        log("PASS four unmodified riders, one continuous shipment, six round trips and a final delivery.")
    finally:
        (RESULTS / "freight.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
