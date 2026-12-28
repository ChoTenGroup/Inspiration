"""Probe sideways travel and short jump presses during M's full-length trips, with a stock control."""
from __future__ import annotations

import argparse
import time

from multistop import arrived, request, run, status
from observer import args_for_observer, attached, send
from rig import RESULTS, check, log
from tools.moving_inputs import evaluate
from verify import body, join
from walk import NAME, pose, press, save_inputs, stage

CONTROL = "LiftTest1"


def trial(p, r, rtt):
    r["observer_rtt_ms"] = rtt
    r["clients"].append(join(p, 1, True, size=(480, 270)))
    args = args_for_observer(lagged=bool(rtt), width=640, height=360)
    with attached(p, args):
        p.send("tp LiftTest1 71.5 64 7.4 180 0")
        time.sleep(.8)
        stage(p, "70.35 64 5.6 180 4")
        time.sleep(.55)
        press("hud off")
        begin = len(p.lines)
        r["batch"] = f"m_motion_{rtt}" + ("_pulse" if p.pulse else "")
        press("record " + r["batch"] + " 3800")
        send("slate still")
        for _ in range(3):
            press("key jump 2", 1.05)
        body(p.status()[NAME], 64)
        for k in range(6):
            rising = k % 2 == 0
            dest = 2 if rising else 0
            n = request(p, dest)
            p.wait("MULTI_DEPART", n, 4)
            t0 = time.monotonic()
            send(f"slate leg{k}")
            if k < 2:
                actions = [(17, "right 32"), (103, "left 32")]
            else:
                times = (16, 57, 98, 139, 174) if rising else (30, 62, 103, 144, 185)
                actions = [(i + (5 if k >= 4 else 0), "jump 2") for i in times]
            for at, action in actions:
                # Restore the compass bearing before each horizontal press. A small accidental
                # camera turn would otherwise add a north/south component to a strafe test.
                if k < 2:
                    time.sleep(max(0, t0 + at / 20 - time.monotonic() - .22))
                    press("look 180 4", .12)
                time.sleep(max(0, t0 + at / 20 - time.monotonic()))
                check(status(p)["phase"] == "MOVE", "Input missed movement")
                send("key " + action)
            arrived(p, r, n, dest, (CONTROL,))
            body(p.status()[NAME], 68.5 if rising else 64)
            here = pose(p)
            check(70.29 <= here["x"] <= 72.71 and abs(here["z"]-5.6) < .01, here)
        press("finish")
        check(not any("Teleported " in line or "MULTI_TELEPORT " in line for line in p.lines[begin:]),
              "Unexpected relocation")
    save_inputs(p.label)
    measure(r, p.label)


def measure(r, name):
    from multistop import TRACES
    from observer import DIR
    r["motion"] = evaluate((DIR / (r["batch"] + ".csv")).read_bytes(),
                           (RESULTS / (name + "-input.txt")).read_text(encoding="utf8"),
                           [(TRACES / t["file"]).read_bytes() for t in r["trips"]], r["pulse"])
    for direction, outcome in zip(("up", "down"), r["motion"]["server"][:2]):
        if not outcome["traverse_passed"]:
            log(f"SHORTFALL {direction}: 32-tick strafe missed the two-block target: {outcome}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--rtt", type=int, choices=(0, 250), default=0)
    parser.add_argument("--pulse", action="store_true")
    opts = parser.parse_args()
    name = f"mobility-{opts.rtt}" + ("-pulse" if opts.pulse else "")
    r = run(name, 66.5, lambda p, d: trial(p, d, opts.rtt), offline=opts.offline, skip_build=opts.skip_build,
            pulse=opts.pulse)
    log(str(r["motion"]))


if __name__ == "__main__":
    main()
