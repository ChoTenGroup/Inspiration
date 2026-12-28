"""Walk around a stationary vanilla passenger as M rises and descends. Mix movement and jumping."""
from __future__ import annotations

import argparse
import time

from multistop import TRACES, arrived, request, run, status
from observer import DIR, args_for_observer, attached, send
from rig import RESULTS, check, log
from tools.moving_inputs import perimeter
from verify import body, join
from walk import NAME, press, save_inputs, stage

CONTROL = "LiftTest1"
SIDES = ("right", "back", "left", "forward")


def circuit(p, report, rtt):
    report["clients"].append(join(p, 1, True, size=(480, 270)))
    report["observer_rtt_ms"] = rtt
    batch = report["batch"] = p.label.replace("-", "_")
    with attached(p, args_for_observer(lagged=bool(rtt), width=640, height=360)):
        p.send("tp LiftTest1 71.5 64 6.5 180 0")
        time.sleep(.8)
        stage(p, "70.31 64 5.31 180 4")
        time.sleep(.51)
        press("hud off")
        before = len(p.lines)
        press(f"record {batch} 2000")
        try:
            for dest in (2, 0):
                n = request(p, dest)
                p.wait("MULTI_DEPART", n, 4)
                start = time.monotonic()
                send("slate " + ("ascent" if dest else "descent"))
                laps = 3 if p.pulse and dest else 1
                for j, key in enumerate(SIDES * laps):
                    at = start + ((16 if dest else 30) + 40*j) / 20
                    time.sleep(max(0, at - time.monotonic() - .22))
                    press("look 180 4", .12)
                    time.sleep(max(0, at - time.monotonic()))
                    check(status(p)["phase"] == "MOVE", "Late key")
                    press(f"key {key} 32", .56)
                    send("key jump 2")
                arrived(p, report, n, dest, (CONTROL,))
                body(p.status()[NAME], 68.5 if dest else 64)
        finally:
            press("finish", .42)
            save_inputs(p.label)
        check(not any("Teleported " in s or "MULTI_TELEPORT" in s for s in p.lines[before:]), "Unexpected relocation")
    report["loops"] = perimeter((DIR / (batch + ".csv")).read_bytes(),
                                (RESULTS / (p.label + "-input.txt")).read_text(encoding="utf8"),
                                [(TRACES / t["file"]).read_bytes() for t in report["trips"]], p.pulse)
    log(str(report["loops"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--pulse", action="store_true")
    parser.add_argument("--rtt", type=int, choices=(0, 250), default=0)
    args = parser.parse_args()
    name = f"perimeter-{args.rtt}" + ("-pulse" if args.pulse else "")
    run(name, 66.5, lambda p, r: circuit(p, r, args.rtt), offline=args.offline,
        skip_build=args.skip_build, pulse=args.pulse)
