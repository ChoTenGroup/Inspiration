"""Remove one M backing block during the old failure window and with a pedestrian under the car."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import re
import time

import lab
import vanilla
from delay import delayed
from multistop import RIDERS, WALKER, arrived, landing, parked_blocks, request, status
from rig import Paper, RESULTS, check, log, saved_stations
from verify import body, join


def riders(p, r, extra):
    for slot in ((1, 2, 4) if extra else (1, 2)):
        r["clients"].append(join(p, slot, slot != 2, lagged=slot == 2, size=(480, 270)))
    landing(p, 0)
    for name, coords in zip(RIDERS, ("70.5 64 5.5", "72.5 64 7.5"), strict=True):
        p.send(f"tp {name} {coords} 180 0")
        time.sleep(.82)
    people = p.status()
    for name in RIDERS:
        body(people[name], 64)


def inspect(p, rising, fault):
    state = status(p, fault)
    players = p.status()
    names = [*RIDERS, WALKER] if rising else list(RIDERS)
    check(state["landing"] == "-1" and state["cross"] == str(rising).lower(), state)
    if fault:
        check(state["shells"] == "0" and state["phase"] == "FAULT" and state["queue"] == "[]" and
              state["destination"] == "-1" and float(state["deck"]) == 68.5, state)
    else:
        check(state["phase"] == "MOVE" and state["shells"] == ("9" if rising else "18"), state)
    for name in names:
        who = players[name]
        body(who, 64 if name == WALKER or fault else None)
        if name == WALKER:
            check(float(who["x"]) == 71.5 and float(who["z"]) == 6.5, who)
        elif fault:
            check(70 <= float(who["x"]) < 73 and 12 <= float(who["z"]) <= 13.5, who)
        else:
            check(float(who["y"]) >= 67, who)
    return dict(state=state, people={name: players[name] for name in names})


def damage(p, r, rising):
    riders(p, r, rising)
    if not rising:
        arrived(p, r, request(p, 2), 2)
    n = request(p, 2 if rising else 1)
    depart = p.lines[p.wait("MULTI_DEPART", n, 4)]
    r["interrupted"] = re.search(r"MULTI_DEPART (M-\d\d-\d+)", depart)[1]
    if rising:
        p.wait("MULTI_CROSS", n, 10)
        # Initial test-fixture placement of the bystander after opening. No subsequent movement.
        p.send(f"tp {WALKER} 71.5 64 6.5 90 -42")
        time.sleep(.55)
        request(p, 1, "QUEUED")
    else:
        request(p, 0, "QUEUED")
        for _ in range(35):
            if int(status(p)["t"]) >= 26:
                break
            time.sleep(.038)
    r["before"] = snapshot = inspect(p, rising, False)
    ticks = int(snapshot["state"]["t"])
    check((126 <= ticks <= 160) if rising else (24 <= ticks <= 44), ticks)
    # Touch only the disposable support, never kill a mob or modify passenger attributes.
    n = p.send("execute if block 72 66 5 minecraft:barrier run setblock 72 66 5 air")
    p.wait("MULTI emergency stop", n, 4)
    p.wait("Invalid support at 66/6", n, 3)
    line = p.lines[p.wait("MULTI_ABORT " + r["interrupted"], n, 3)]
    check(line.endswith("teleports=2"), line)
    check(sum("MULTI_TELEPORT " in s for s in p.lines[n:]) == 2, "Unexpected evacuation count")
    parked_blocks(p, 2, -1, rising)
    time.sleep(.56)
    for to in (1, 0, 2):
        request(p, to, "FAULT")
        time.sleep(.53)
        r.setdefault("after", []).append(inspect(p, rising, True))
    parked_blocks(p, 2, -1, rising)
    check(sum("MULTI emergency stop" in line for line in p.lines) == 1, "Wrong emergency count")
    check(not any("MULTI_DOCK" in s or "MULTI_DEPART" in s for s in p.lines[n:]), "False arrival")
    log(f"{p.label}: pre-test tick {ticks}, fault tick {r['after'][0]['state']['t']}, "
        f"two riders evacuated, passage remained {'clear' if rising else 'locked'}")


def recovery(p, r):
    r["restored"] = landing(p, 0)
    r["clients"].append(join(p, 4, True, size=(640, 360)))
    who = p.status()[WALKER]
    check(float(who["x"]) == .5 and float(who["z"]) == 11.5, who)
    p.send(f"tp {WALKER} 71.5 64 6.5 180 0")
    time.sleep(.68)
    for to in (2, 1, 0):
        arrived(p, r, request(p, to), to, (WALKER,))
    check(not any("MULTI emergency" in s or "MULTI_ABORT" in s for s in p.lines), "Recovery failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    opts = parser.parse_args()
    lab.prepare()
    if not opts.skip_build:
        lab.build(opts.offline)
    lab.deploy()
    with saved_stations(), delayed(250):
        for label in ("fault-reserve", "fault-passage", "fault-restart"):
            r = dict(time_utc=datetime.now(timezone.utc).isoformat(), multi_sha256=lab.digest(lab.MULTI),
                     pack_sha1=lab.digest(lab.PACK, "sha1"), plugin_sha256=lab.digest(lab.PLUGIN),
                     client_sha1=vanilla.CLIENT, middle=66., client2_delay_ms=250, clients=[], trips=[], passed=False)
            try:
                with Paper(label, multi=True, middle=66.) as p:
                    if label == "fault-restart":
                        recovery(p, r)
                    else:
                        damage(p, r, label == "fault-passage")
                r["passed"] = True
            finally:
                (RESULTS / (label + ".json")).write_text(json.dumps(r, indent=2) + "\n", encoding="utf8")
    log("PASS M failure, evacuation, occupied passage, restarts and restored 0-2-1-0")


if __name__ == "__main__":
    main()
