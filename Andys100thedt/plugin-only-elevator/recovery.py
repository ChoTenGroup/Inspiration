"""Deliberately interrupt local fixtures. Never run these checks against an external server."""
from __future__ import annotations

import argparse
import csv
import json
import re
import time

import lab
from rig import Paper, RESULTS, TRACES, check, log, saved_stations
from verify import PLAYERS, body, join, landing, trip


class Interrupted(Paper):
    def __init__(self):
        super().__init__("recovery")
        self.aborts = []

    def expect(self, bay, start):
        i = self.wait(f"DEPART {bay}-0-", start)
        trace = re.search(r"DEPART ([BDE]-0-\d+) ", self.lines[i])[1]
        self.aborts.append(trace)
        return trace

    def check_log(self, issues):
        # Only accept these predeclared interruptions in this one fixture.
        expected = ["Emergency stop E", *[f"TRACE {key} aborted" for key in self.aborts]]
        check(len(issues) == len(expected) and all(sum(s.endswith(x) for s in issues) == 1 for x in expected),
              f"Unexpected errors or missing interruptions: {issues}")
        check(any("IllegalStateException: Ram removed" in line for line in self.lines), "Wrong emergency")


def interrupt(p, result):
    p.reset()
    result["clients"] = [join(p, 1, True), join(p, 2, True)]
    p.stage("B", 0, PLAYERS[:1])
    p.stage("D", 0, PLAYERS[1:])
    n = p.send("lift call B 1", "lift call D 1")
    b = p.expect("B", n)
    d = p.expect("D", n)
    time.sleep(.85)
    moving = p.status()
    check(moving["LiftTest1"]["riding"] == moving["LiftTest2"]["modified"] == "true", moving)
    n = p.send("lift reset B 0", "lift reset D 0")
    for trace in (b, d):
        p.wait("TRACE " + trace + " aborted", n)
    clear = p.status()
    for bay, name in zip(("B", "D"), PLAYERS):
        landing(clear, bay, 0, [name])
        check(float(clear[name]["z"]) >= 6, clear[name])
    result["reset"] = [b, d]
    log("Admin reset released B seat and D modifiers; both riders outside at Y64.")

    p.speed("PULSE")
    p.stage("E", 0, PLAYERS)
    n = p.send("lift call E 1")
    emergency = p.expect("E", n)
    time.sleep(2.2)
    check(float(p.status()["LiftTest1"]["y"]) > 64.5, "Not rising")
    # Simulate a mob cleanup affecting only the lab's own lower piston.
    n = p.send("execute positioned 25.5 61 0.5 run minecraft:kill "
               "@e[type=minecraft:shulker,tag=lift_lab,distance=..1,limit=1]")
    p.wait("Emergency stop E", n, 5)
    p.wait("TRACE " + emergency + " aborted", n)
    time.sleep(.35)
    safe = p.status()
    landing(safe, "E", 0, PLAYERS)
    check(safe["E"]["breaker"] == safe["E"]["power"] == "false" and safe["E"]["valve"] == "true", safe)
    check(all(float(safe[name]["z"]) >= 6 for name in PLAYERS), safe)
    n = p.send("lift call E 1")
    p.wait("CALL E to=1 NO_POWER", n)
    result["emergency"] = emergency
    log("Missing support stopped E, isolated the breaker and evacuated both riders.")

    p.send("lift power E on")
    p.speed("PULSE")
    p.stage("E", 0, PLAYERS)
    n = p.send("lift call E 1")
    result["interrupted"] = p.expect("E", n)
    time.sleep(4)
    n = p.send("lift valve close")
    p.wait("VALVE E false", n)
    state = p.status()
    check(state["E"]["phase"] == "RUN" and state["E"]["power"] == "false", state)
    check(all(65 < float(state[name]["y"]) < 67.5 for name in PLAYERS), state)
    # Leaving the context now issues a real, graceful server stop during the ascent.
    result["during_stop"] = {name: state[name] for name in ("E", *PLAYERS)}


def restart(p, result):
    restored = p.status()
    landing(restored, "E", 0, [])
    check(restored["E"]["power"] == restored["E"]["valve"] == "false", restored)
    check(restored["E"]["breaker"] == "true", restored)
    result["restored"] = restored["E"]
    # Read the physical mechanism, not just its controller. All nine cells must be ready.
    conditions = [f"if block {x} 63 {z} minecraft:polished_tuff_slab[type=top] "
                  f"if block {x} 64 {z} minecraft:air if block {x} 65 {z} minecraft:air "
                  f"if block {x} 66 {z} minecraft:air if block {x} 67 {z} minecraft:air "
                  f"if block {x} 68 {z} minecraft:air" for x in (24, 25, 26) for z in (-1, 0, 1)]
    for index, condition in enumerate(conditions):
        marker = f"plinth-clear-{index}"
        i = p.send(f"execute {condition} run say {marker}")
        p.wait(marker, i, 3)
    result["base_cells"] = len(conditions)
    result["rejoins"] = [join(p, 1, True), join(p, 2, True)]
    lobby = p.status()
    for name in PLAYERS:
        body(lobby[name], 64)
        check(float(lobby[name]["z"]) > 10, lobby)
    p.send("lift valve open")
    p.speed("PULSE")
    result["next_trip"] = trip(p, "E", 0, PLAYERS, "PULSE")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args()
    lab.prepare()
    if not args.skip_build:
        lab.build(args.offline)
    lab.deploy()
    result = dict(plugin_sha256=lab.digest(lab.PLUGIN), passed=False)
    try:
        with saved_stations():
            with Interrupted() as paper:
                interrupt(paper, result)
            with (TRACES / (result["interrupted"] + ".csv")).open() as source:
                samples = list(csv.DictReader(source))
            check(65 <= int(samples[-1]["backing"]) < 68 and int(samples[-1]["tick"]) < 192,
                  "Shutdown did not interrupt the extended plinth")
            with Paper("recovery-restart") as after:
                restart(after, result)
        result["passed"] = True
        log("PASS live reset, lost support, server stop while occupied and return to service.")
    finally:
        (RESULTS / "recovery.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
