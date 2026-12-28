"""Independent physical witness. Drop two stock clients off temporary slabs, one above E."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import time

import lab
from rig import Paper, RESULTS, SPEEDS, check, log, saved_stations
from verify import PLAYERS, join, landing


def experiment(p, inside, outside, speed):
    """No teleports or other movement commands during the observation window."""
    p.reset("E")
    p.speed(speed)
    slab = "minecraft:polished_tuff_slab[type=bottom]"
    p.send(f"setblock 25 68 0 {slab}", f"setblock 23 68 0 {slab}",
           f"tp {inside} 25.5 68.5 0.5", f"tp {outside} 23.5 68.5 0.5")
    time.sleep(.9)
    before = p.status()
    for rider in PLAYERS:
        check(before[rider]["y"] == "68.50000" and before[rider]["hp"] == "20.00", before[rider])
    first = p.send("lift call E 1")
    idx = p.wait("DEPART E-0-", first)
    check("people=0" in p.lines[idx], p.lines[idx])
    samples = []
    removed = None
    # Release at the same requested lower-stage height in each speed profile.
    target = {"NORMAL": 22, "SLOW": 43, "PULSE": 64}[speed]
    deadline = time.monotonic() + 18
    while time.monotonic() < deadline:
        state = p.status()
        tick, phase = int(state["E"]["t"]), state["E"]["phase"]
        if phase == "OPEN":
            break
        if removed is None and phase == "RUN" and tick >= target:
            # The block between these two slabs is already air. One world update for both sides.
            p.send("fill 23 68 0 25 68 0 air")
            removed = tick
        row = {"tick": tick, "phase": phase}
        for key, rider in (("above", inside), ("beside", outside)):
            pos = state[rider]
            check(pos["riding"] == pos["modified"] == "false", (tick, pos))
            check(float(pos["gravity"]) == .08 and all(pos[k] == before[rider][k] for k in ("x", "z")), (tick, pos))
            row[key] = [float(pos["y"]), float(pos["hp"])]
        samples.append(row)
        time.sleep(.041)
    path, _ = p.arrived("E", 1, first)
    check(len(path.read_text().splitlines()) == 1, "A rider was registered at departure")
    after = p.status()
    landing(after, "E", 1, [inside])
    check(after[outside]["y"] == "64.00000", after[outside])
    bottom = min(s["above"][0] for s in samples)
    damage = 20 - min(s["beside"][1] for s in samples)
    check(64.5 < bottom < 67.5 and min(s["above"][1] for s in samples) == 20, bottom)
    check(damage > 0, "The control outside E did not take fall damage")
    log(f"{speed} no riders at dispatch. {inside} fell to {bottom:.4f}, arrived 68.5. "
        f"{outside} fell to 64 and lost {damage:g} HP.")
    return {"inside": inside, "outside": outside, "speed": speed, "tick_before_release": removed, "trace": path.name,
            "min_y_above_lift": bottom, "control_damage": damage, "samples": samples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--offline", action="store_true")
    opts = parser.parse_args()
    lab.prepare()
    if not opts.skip_build:
        lab.build(opts.offline)
    lab.deploy()
    evidence = {"time": datetime.now(timezone.utc).isoformat(), "plugin_sha256": lab.digest(lab.PLUGIN),
                "passed": False, "drops": []}
    with saved_stations(), Paper("drop") as p:
        p.reset()
        evidence["clients"] = [join(p, 1, True), join(p, 2, True)]
        for speed in SPEEDS:
            for inside, outside in (PLAYERS, PLAYERS[::-1]):
                try:
                    evidence["drops"].append(experiment(p, inside, outside, speed))
                finally:
                    # Reset the disposable test fixtures between trials, including control health.
                    p.send(f"effect give {outside} minecraft:instant_health 1 1 true",
                           "setblock 23 68 0 air", "tp LiftTest1 0.5 64 11.5", "tp LiftTest2 1.5 64 11.5")
                    time.sleep(.7)
    evidence["passed"] = True
    (RESULTS / "drop.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf8")
    log("PASS recipient swap and matched free fall.")


if __name__ == "__main__":
    main()
