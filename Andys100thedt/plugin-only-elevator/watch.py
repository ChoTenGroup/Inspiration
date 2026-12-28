"""Side view of two unmodified players on E. The third JVM observes without boarding."""
from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import time

import lab
from delay import delayed
from observer import DIR, args_for_observer, attached
from rig import Paper, RESULTS, SPEEDS, check, feet, log, samples, saved_stations
from verify import PLAYERS, analyze, join, landing
from walk import encode, press, snap, stage, wait_file


def report(samples_):
    a = sorted(abs(v) for v in samples_)
    return {"p95": round(a[math.ceil(.95 * len(a)) - 1], 6), "max": round(a[-1], 6)}


def measure(p, label, floor, speed):
    name = label + (speed.lower() if speed != "NORMAL" else "") + ("up" if floor == 0 else "down")
    observations = DIR / (name + ".csv")
    before = observations.stat().st_mtime_ns if observations.exists() else 0
    press(f"record {name} {samples('E', floor, speed) + 56}")
    n = p.send(f"lift call E {1-floor}")
    path, _ = p.arrived("E", 1-floor, n)
    state = p.status()
    landing(state, "E", 1-floor, PLAYERS)
    trip = analyze(path, state, PLAYERS, speed)
    with wait_file(observations, before).open() as f:
        rows = list(csv.DictReader(f))
    fields = ("e_deck", "remote1", "remote2")
    for row in rows:
        check(float(row["y"]) == 64 and row["passenger"] == "false", row)
    for field in fields:
        check(abs(float(rows[0][field])-feet("E", floor)) < .01, rows[0])
        check(abs(float(rows[-1][field])-feet("E", 1-floor)) < .01, rows[-1])
    moving = [[float(r[k]) for k in fields] for r in rows if 64.005 < float(r["e_deck"]) < 68.495]
    check(len(moving) >= 45 and all(math.isfinite(v) for r in moving for v in r), "Incomplete side view")
    trip["side"] = {
        "observations": observations.name, "samples": len(moving),
        "first_to_deck": report(a - d for d, a, b in moving),
        "second_to_deck": report(b - d for d, a, b in moving),
        "between_feet": report(b - a for d, a, b in moving)
    }
    log(f"{name} {trip['side']}")
    return trip


def record_film(p, label, speed):
    # Use a separate round trip. Screenshot bandwidth must not bias the position measurements.
    batch = "witness_" + str(int(time.time()))
    lengths = tuple(samples("E", floor, speed) + 61 for floor in (0, 1))
    for floor, leg in enumerate(("u", "d")):
        press(f"burst {batch}{leg} {lengths[floor]}", .13)
        n = p.send(f"lift call E {1-floor}")
        path, _ = p.arrived("E", 1-floor, n)
        state = p.status()
        landing(state, "E", 1-floor, PLAYERS)
        analyze(path, state, PLAYERS, speed)
        time.sleep(1.75)
    suffix = "-" + speed.lower() if speed != "NORMAL" else ""
    return encode(batch, True, RESULTS / (label + suffix + ".mp4"), lengths)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--film", action="store_true", help="Record a separate silent round trip for each speed")
    ap.add_argument("--rtt", type=int, default=0, help="Extra delay for LiftTest2 only")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    args = ap.parse_args()
    if args.film and not shutil.which("ffmpeg"):
        ap.error("Install ffmpeg or omit --film.")
    lab.prepare()
    if not args.skip_build:
        lab.build(args.offline)
    lab.deploy()
    observer = args_for_observer(width=960, height=540)
    label = "side" + str(args.rtt)
    result = {"method": "Two stock clients with Observer on the ground beside E",
              "plugin_sha256": lab.digest(lab.PLUGIN), "passed": False, "rtt": args.rtt}
    out = RESULTS / (label + ".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    with saved_stations(), delayed(args.rtt), Paper(label) as p:
        p.reset()
        result["clients"] = [join(p, 1, True, size=(640, 360)), join(p, 2, True, bool(args.rtt), (640, 360))]
        with attached(p, observer):
            press("hud off")
            stage(p, "19.35 64 -3.55 -55 -14")
            # Both riders stand diagonally apart, facing the side of the machine.
            p.send("tp LiftTest1 24.86 64 1.16 133 5", "tp LiftTest2 26.14 64 -0.16 107 3")
            time.sleep(1.5)
            result["trips"] = []
            for speed in SPEEDS:
                p.speed(speed)
                for floor in (0, 1):
                    result["trips"].append(measure(p, label, floor, speed))
            if args.film:
                result["frames"] = {}
                for speed in reversed(SPEEDS):
                    p.speed(speed)
                    result["frames"][speed] = record_film(p, label, speed)
                n = p.send("lift call E 1")
                p.wait("DEPART E-0-", n)
                result["photo"] = snap(label + "_riders", 1.52).name
                result["photo_high"] = snap(label + "_high", .96).name
                p.arrived("E", 1, n)
                landing(p.status(), "E", 1, PLAYERS)
    result["passed"] = True
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    log("PASS both remote players observed.")


if __name__ == "__main__":
    main()
