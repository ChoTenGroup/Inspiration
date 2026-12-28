"""F fault drill. Displace a single tagged support after the crossing opens, then restart Paper."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import re
import time

import lab
import vanilla
from crossing import RIDERS, WALKER, compare_air, docked, status
from delay import delayed
from rig import Paper, RESULTS, check, log, saved_stations
from verify import body, join

PEOPLE = (*RIDERS, WALKER)
SHELL = "type=minecraft:shulker,tag=lift_gantry"


def inspect(p, fault=False):
    state = status(p, fault=fault)
    rows = p.status()
    for name in PEOPLE:
        body(rows[name], 64 if fault or name == WALKER else None)
    check(tuple(float(rows[WALKER][k]) for k in "xyz") == (55.5, 64., 6.5), rows[WALKER])
    if fault:
        check(state["shells"] == "0" and float(state["deck"]) == 68.5, state)
        for rider in RIDERS:
            check(53 < float(rows[rider]["x"]) < 58 and 9.5 < float(rows[rider]["z"]) < 14, rows[rider])
    else:
        check(state["shells"] == "9" and 67 <= float(state["deck"]) < 68, state)
        check(all(float(rows[r]["y"]) >= 67 for r in RIDERS), rows)
    check(state["cross"] == "true" and state["landing"] == "-1", state)
    return dict(state=state, people={name: rows[name] for name in PEOPLE})


def physical(p, high):
    compare_air(p, True)
    if high:
        compare_air(p)
    # Never trust a counter by itself. Test for real entities, floor blocks and both front doors.
    test = [f"unless entity @e[{SHELL}]"]
    for x in range(54, 57):
        for z in range(5, 8):
            slab = "polished_tuff_slab[type=bottom]" if high else "air"
            test.append(f"if block {x} 68 {z} minecraft:{slab}")
        for y in (64, 69):
            gate = "waxed_exposed_copper_grate" if high or y == 69 else "air"
            test.extend(f"if block {x} {y + dy} 8 minecraft:{gate}" for dy in range(3))
    mark = "F_physical_" + ("high" if high else "low")
    start = p.send("execute " + " ".join(test) + " run say " + mark)
    p.wait(mark, start, 3)


def interrupt(p, report):
    for i in (1, 2, 4):
        report["clients"].append(join(p, i, i != 2, lagged=i == 2, size=(640, 360)))
    p.send(f"tp {WALKER} 50.2 64 6.5 -90 -10", "tp LiftTest2 56.5 64 7.5 90 0")
    time.sleep(.9)
    p.send("tp LiftTest1 54.5 64 5.5 90 0")
    time.sleep(.8)
    pre = p.status()
    for name, pos in zip(RIDERS, ((54.5, 5.5), (56.5, 7.5)), strict=True):
        body(pre[name], 64)
        check(tuple(float(pre[name][k]) for k in "xz") == pos, pre[name])
    n = p.send("gantry call 1")
    line = p.lines[p.wait("F_DEPART F-0-", n, 5)]
    report["interrupted"] = re.search(r"F_DEPART (F-0-\d+)", line)[1]
    p.wait("F_CROSS tick=126 y=67.0", n, 14)
    compare_air(p)
    # The third unmodified client stands beneath the load. Walking is tested separately in traverse.py.
    p.send(f"tp {WALKER} 55.5 64 6.5 -90 -40")
    time.sleep(.46)
    for _ in range(3):
        report["before"].append(inspect(p))
        time.sleep(.11)
    check(float(report["before"][-1]["state"]["deck"]) > float(report["before"][0]["state"]["deck"]), "Not moving")
    # Simulate another plugin moving a support. Do not kill it, alter loot rules or touch any other entity.
    n = p.send(f"execute positioned 56.5 66 5.5 run minecraft:teleport @e[{SHELL},distance=..0.25,limit=1] 50.5 64 6.5")
    p.wait("F emergency stop", n, 3)
    p.wait("Missing, turned or uneven support at 66/6", n, 3)
    physical(p, True)
    time.sleep(.5)
    for i in range(4):
        report["after"].append(inspect(p, True))
        if i == 0:
            p.send("gantry call 0", "gantry call 1")
        time.sleep(.58)
    check(not any("F_DOCK " in line or "F_REQUEST " in line for line in p.lines[n:]), "Accepted a call after fault")
    check(sum("F emergency stop" in line for line in p.lines) == 1, "Wrong fault count")
    physical(p, True)
    log("Both passengers outside, unmodified third player untouched below. Both front doors locked.")


def resume(p, report):
    initial = report["restored"] = status(p)
    check(initial["phase"] == "OPEN" and initial["floor"] == initial["landing"] == "0"
          and initial["shells"] == "0" and initial["cross"] == "false" and float(initial["deck"]) == 64, initial)
    physical(p, False)
    report["rejoined"] = join(p, 4, True, size=(640, 360))
    lobby = p.status()[WALKER]
    body(lobby, 64)
    check((float(lobby["x"]), float(lobby["z"])) == (.5, 11.5), lobby)
    p.send(f"tp {WALKER} 55.5 64 6.5 180 0")
    time.sleep(.75)
    for floor in (1, 0):
        n = p.send(f"gantry call {floor}")
        report["trips"].append(docked(p, n, floor, riders=(WALKER,)))
    physical(p, False)
    check(not any("F emergency stop" in line for line in p.lines), "Unexpected second stop")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args()
    lab.prepare()
    if not args.skip_build:
        lab.build(args.offline)
    lab.deploy()
    report = dict(time_utc=datetime.now(timezone.utc).isoformat(), plugin_sha256=lab.digest(lab.PLUGIN),
                  gantry_sha256=lab.digest(lab.GANTRY), pack_sha1=lab.digest(lab.PACK, "sha1"),
                  client_sha1=vanilla.CLIENT, client2_delay_ms=250, passed=False,
                  clients=[], before=[], after=[], trips=[])
    try:
        with saved_stations():
            with delayed(250), Paper("overhead", gantry=True) as p:
                interrupt(p, report)
            with Paper("overhead-restart", gantry=True) as p:
                resume(p, report)
        report["passed"] = True
        log("PASS F support displacement with a pedestrian below, restart and return trip")
    finally:
        (RESULTS / "overhead.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
