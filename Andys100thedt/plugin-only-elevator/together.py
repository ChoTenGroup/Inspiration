"""Start all seven bays together. Stock clients ride E, F and M while E loses power and M diverts."""
from __future__ import annotations

import argparse
import time

import crossing
import multistop as multi
from rig import CENTER, check, log
from verify import analyze, body, join, landing

E, F, M = "LiftTest1", "LiftTest4", "LiftTest2"


def simultaneous(p, r, up):
    a, b = (0, 1) if up else (1, 0)
    n = p.send(*(f"lift call {bay} {b}" for bay in CENTER), f"gantry call {b}", f"multilift call {2*b}")
    for mark in (f"DEPART E-{a}-", f"F_DEPART F-{a}-", f"MULTI_DEPART M-{2*a}{2*b}-"):
        p.wait(mark, n, 5)
    time.sleep(.5)
    live = p.status()
    f, m = crossing.status(p), multi.status(p)
    check(all(live[bay]["phase"] == "RUN" and live[bay]["gates"] == "true,true" for bay in CENTER), live)
    check(f["phase"] == m["phase"] == "MOVE" and f["landing"] == m["landing"] == "-1", (f, m))
    for person in (E, F, M):
        body(live[person])
    r.setdefault("concurrent", []).append({**live, "F": f, "M": m})
    if up:
        edge = p.send("lift power E off", "multilift call 1")
        p.wait("POWER E false", edge, 3)
        p.wait("MULTI_REQUEST to=1 INSERTED", edge, 3)
        second = multi.arrived(p, r, n, 1, (M,), waiting=True)
    paths = {bay: p.arrived(bay, b, n)[0] for bay in CENTER}
    bodies = p.status()
    for bay in CENTER:
        landing(bodies, bay, b, (E,) if bay == "E" else ())
    check(bodies["E"]["power"] == str(not up).lower(), bodies["E"])
    r.setdefault("hydraulic", []).append(analyze(paths["E"], bodies, [E], "SLOW"))
    if up:
        edge = p.send("lift call E 0")
        p.wait("CALL E to=0 NO_POWER", edge, 3)
    r.setdefault("gantry", []).append(crossing.docked(p, n, b, (F,)))
    multi.arrived(p, r, second if up else n, b*2, (M,))
    for name in (E, F, M):
        body(p.status()[name], 64 + 4.5*b)
    log("All seven bays docked. E, F, M riders at Y" + str(64 + 4.5*b))


def session(p, report):
    p.reset()
    p.speed("SLOW")
    for slot in (1, 2, 4):
        report["clients"].append(join(p, slot, slot != 2, lagged=slot == 2, size=(480, 270)))
    p.send(f"tp {E} 25.5 64 0.5 180 0", f"tp {F} 55.5 64 6.5 180 0", f"tp {M} 71.5 64 6.5 180 0")
    time.sleep(1.2)
    s = p.status()
    for name in (E, F, M):
        body(s[name], 64)
    start = len(p.lines)
    simultaneous(p, report, True)
    p.wait("POWER E true", p.send("lift power E on"), 3)
    simultaneous(p, report, False)
    check(not any("Teleported " in s or "emergency stop" in s for s in p.lines[start:]), "Unexpected intervention")
    idle = p.status()
    check(idle["RUNTIME"]["tagged"] == idle["RUNTIME"]["scenery"] == "243", idle)
    check(crossing.status(p)["shells"] == multi.landing(p, 0)["shells"] == "0", "Support leak")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args()
    multi.run("together", 66.5, session, gantry=True, offline=args.offline, skip_build=args.skip_build)
