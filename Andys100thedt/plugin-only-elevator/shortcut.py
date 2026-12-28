"""Walk underneath M and board at the same X,Z upstairs after a late call."""
from __future__ import annotations

import argparse
import csv
import time

from multistop import RIDERS, TRACES, arrived, request, run, status, verify_blocks
from observer import DIR, args_for_observer, attached
from pickup import conclude, mark
from rig import check, log
from route import Camera, walk_to
from verify import join
from walk import NAME, move, press, save_inputs, snap, stage


def passage(p):
    for x in (69, 70, 71, 72, 73):
        verify_blocks(p, [(f"{x} {y} {z}", "air") for y in (64, 65) for z in (5, 6, 7)], f"clear_{x}")


def walkthrough(p, r):
    c = Camera(p, False)
    stage(p, "67.6 64 6.5 -90 0")
    press("hud off")
    for name, z in zip(RIDERS, (5.6, 7.4), strict=True):
        p.send(f"tp {name} 72.4 64 {z} 90 0")
        time.sleep(.85)

    before = len(p.lines)
    batch = r["batch"] = f"shortcut_{int(time.time())}"
    press(f"record {batch} 3200")
    move("forward", 12)
    wall = mark(p, r, "grille", 64)
    check(abs(wall["x"] - 68.7) < .001, wall)
    move("back", 9)
    snap("m_closed")
    n = request(p, 2)
    p.wait("MULTI_CROSS tick=126 y=67.0", n, 12)
    # The west door of stop 1 sits directly on top of the opening. It must stay shut.
    verify_blocks(p, [("69 67 6", "waxed_exposed_copper_grate")], "west_above")
    passage(p)
    move("forward", 22)
    here = mark(p, r, "beneath", 64)
    check(71.1 < here["x"] < 71.9, here)
    request(p, 1, "QUEUED")
    c.turn(-90, -42)
    snap("m_under")
    pos = arrived(p, r, n, 2, waiting=True)
    with (TRACES / r["trips"][0]["file"]).open() as f:
        rows = [s for s in csv.DictReader(f) if s["player"] == NAME and 70 <= float(s["x"]) < 73]
    check(len(rows) > 12 and all(s["cross"] == "true" and float(s["y"]) == 64 and float(s["hp"]) == 20
                                  and s["riding"] == "false" for s in rows), "Insufficient clearance")
    check(rows[0]["forward"] == "true" and 67 <= float(rows[0]["deck"]) < 68.5, rows[0])
    r["under"] = dict(tick=int(rows[0]["tick"]), deck=float(rows[0]["deck"]), samples=len(rows))
    p.wait("MULTI_OBSTACLE PASSAGE", pos, 4)
    c.turn(-90, 0)
    walk_to(c, 76.3, 6.5)
    mark(p, r, "east", 64)
    # Re-enter during the seven-second dwell, then deliberately overstay it.
    walk_to(c, 71.5, 6.5)
    c.turn(90, -27)
    for _ in range(20):
        s = status(p)
        check(s["phase"] == "WAIT" and s["destination"] == "1" and s["cross"] == "true"
              and s["blocked"] == "PASSAGE", s)
        if int(s["remaining"]) == 24:
            break
        time.sleep(.5)
    time.sleep(1.4)
    r["hold"] = s = status(p)
    check(s["remaining"] == "24" and s["cross"] == "true" and s["blocked"] == "PASSAGE", s)
    check(not any("MULTI_LOCK" in line for line in p.lines[pos:]), "Locked above walker")
    passage(p)
    snap("m_wait")
    walk_to(c, 68.5, 6.5)
    below = mark(p, r, "lower", 64)
    p.wait("MULTI_LOCK from=2", pos, 4)
    verify_blocks(p, [(f"69 {y} 6", "waxed_exposed_copper_grate") for y in (64, 65, 67, 68)], "west_locked")
    walk_to(c, 68.5, 13.55)
    walk_to(c, 66.5, 13.55)
    walk_to(c, 66.5, 6.5)
    pos = arrived(p, r, pos, 1)
    verify_blocks(p, [("69 64 6", "waxed_exposed_copper_grate"), ("69 67 6", "air")], "west_only")
    c.turn(-90, 3)
    snap("m_shortcut")
    walk_to(c, 68.5, 6.5)
    above = mark(p, r, "upper", 66.5)
    check(abs(above["x"] - below["x"]) < .24 and abs(above["z"] - below["z"]) < .24, (above, below))
    walk_to(c, 70.75, 6.5)
    n = c.operate((70.5, 68.5, 4.12), "MULTI_REQUEST to=0 ACCEPTED")
    c.turn(20, 2)
    arrived(p, r, n, 0, (*RIDERS, NAME))
    walk_to(c, 71.5, 12.50)
    mark(p, r, "exit", 64)
    conclude(p, r, DIR / (batch + ".csv"), before)
    log(f"Crossed below at {r['under']}, met the same car upstairs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    options = parser.parse_args()
    args = args_for_observer(width=960, height=540)

    def visit(p, report):
        for slot in (1, 2):
            report["clients"].append(join(p, slot, slot == 1, lagged=slot == 2, size=(480, 270)))
        with attached(p, args):
            walkthrough(p, report)
        save_inputs(p.label)

    run("shortcut", 66.5, visit, offline=options.offline, skip_build=options.skip_build)


if __name__ == "__main__":
    main()
