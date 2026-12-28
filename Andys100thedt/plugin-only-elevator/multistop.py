"""Test the three-stop annex with stock 26.2 passengers. One placement, then every direction."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import re
import time

import lab
import vanilla
from delay import delayed
from rig import Paper, RESULTS, check, log, saved_stations
from tools.multi_checks import audit, heights
from verify import body, join

RIDERS = ("LiftTest1", "LiftTest2")
WALKER = "LiftTest4"
TRACES = lab.RUN / "plugins/MultiStopLab/traces"
GATE = "waxed_exposed_copper_grate"


def status(p, fault=False):
    i = p.send("multilift status")
    row = p.lines[p.wait("MULTI phase=", i, 4)].split("MULTI ", 1)[1]
    state = dict(s.split("=", 1) for s in row.split())
    check(state["fault"] == str(fault).lower() and float(state["middle"]) == p.middle, state)
    check(state["pulse"] == str(p.pulse).lower(), state)
    return state


def verify_blocks(p, tests, label):
    command = "execute " + " ".join("if block " + pos + " minecraft:" + kind for pos, kind in tests)
    marker = "M_VERIFY_" + label
    n = p.send(command + " run say " + marker)
    p.wait(marker, n, 3)


def landing(p, floor):
    """Check actual world blocks, not just the controller state and entity trace."""
    state = status(p)
    height = heights(p.middle)[floor]
    check(state["phase"] in ("OPEN", "WAIT") and state["floor"] == state["landing"] == str(floor), state)
    check(state["shells"] == "0" and float(state["deck"]) == height and
          state["cross"] == str(floor == 2).lower(), state)
    parked_blocks(p, floor, floor, floor == 2)
    return state


def parked_blocks(p, floor, open_door, crossing):
    height = heights(p.middle)[floor]
    for k, y in ((0, 64), (2, 69)):
        verify_blocks(p, [(f"{x} {y+j} 8", "air" if open_door == k else GATE)
                          for x in (70, 71, 72) for j in range(3)], f"at_{floor}_gate_{k}")
    verify_blocks(p, [(f"69 {y} {z}", "air" if open_door == 1 else GATE)
                      for z in (5, 6, 7) for y in range(67 if p.middle == 66.5 else 66, 70)],
                  f"at_{floor}_gate_1")
    verify_blocks(p, [(f"{x} {y} {z}", "air" if crossing else GATE)
                      for x in (69, 73) for y in (64, 65) for z in (5, 6, 7)], f"at_{floor}_sides")
    verify_blocks(p, [(f"{x} {y} 4", "stone_button" if open_door == k else "waxed_weathered_copper")
                      for k, y in enumerate((65, 68, 70)) for x in (70, 72)], f"at_{floor}_controls")
    for x in (70, 71, 72):
        column = []
        for z in (5, 6, 7):
            for y in range(63, 69):
                kind = "smooth_stone" if y == 63 else "air"
                if height == y + .5:
                    kind = "polished_tuff_slab[type=bottom]"
                elif floor == 1 and height == y+1:
                    kind = "polished_tuff"
                column.append((f"{x} {y} {z}", kind))
        verify_blocks(p, column, f"at_{floor}_column_{x}")
    n = p.send("execute unless entity @e[type=minecraft:shulker,tag=lift_multistop] run say M_VERIFY_no_shells")
    p.wait("M_VERIFY_no_shells", n, 3)


def request(p, floor, expected="ACCEPTED"):
    n = p.send(f"multilift call {floor}")
    p.wait(f"MULTI_REQUEST to={floor} {expected}", n, 3)
    return n


def last_west_tick(middle, pulse, origin=0):
    if origin == 2:
        return 81
    if origin != 0 or middle not in (66., 66.5):
        raise ValueError("A west diversion needs a through journey")
    if pulse:
        return 274 if middle == 66.5 else 213
    return 94 if middle == 66.5 else 69


def scheduled_west(p, desired):
    """Issue a console call on the next Paper tick. Always return the actual server response."""
    limit = time.monotonic() + 32
    while time.monotonic() < limit:
        state = status(p)
        remaining = desired - int(state["t"])
        if state["phase"] != "MOVE" or state["destination"] == "1":
            raise RuntimeError("The visitor already changed the route")
        if remaining <= 1:
            break
        if remaining > 15:
            time.sleep(min(.45, (remaining-12)/20))
    else:
        raise TimeoutError("No matching departure tick")
    n = p.send("multilift call 1")
    return p.lines[p.wait("MULTI_REQUEST to=1 ", n, 3)].split("MULTI_REQUEST ", 1)[1]


def arrived(p, report, n, target, riders=RIDERS, *, waiting=False, validate=True):
    timeout = time.monotonic() + (60 if p.pulse else 28)
    for _ in range(2000):
        pos = next((i for i in range(n, len(p.lines)) if "MULTI_DOCK M-" in p.lines[i]), -1)
        if pos >= 0:
            break
        check(not any("MULTI emergency" in line for line in p.lines[n:]), "Emergency stop. Inspect " + p.label)
        check(time.monotonic() < timeout, "\n".join(p.lines[-12:]))
        time.sleep(.04)
    line = p.lines[pos]
    match = re.search(r"MULTI_DOCK (M-\d\d-\d+) floor=(\d) y=([\d.]+) teleports=0", line)
    check(match and int(match[2]) == target and float(match[3]) == heights(p.middle)[target], line)
    file = match[1] + ".csv"
    trip = audit((TRACES / file).read_bytes(), file, p.middle, riders, p.pulse)
    check(trip["end"] == target and trip["waiting"] == waiting, trip)
    depart = next((j for j in range(pos - 1, -1, -1) if "MULTI_DEPART " + match[1] in p.lines[j]), -1)
    check(depart >= 0 and not any("Teleported " in s or "MULTI_TELEPORT " in s for s in p.lines[depart:pos]),
          "Placement during ride")
    report["trips"].append(trip)
    if validate:
        state = landing(p, target)
        check((state["phase"] == "WAIT") == waiting, state)
    actors = p.status()
    for name in riders:
        body(actors[name], heights(p.middle)[target])
    log(f"{file}: {trip['start']} -> {target}  riders={len(riders)}  t={trip['ticks']}  "
        f"divert={trip['changed']}  waiting={waiting}")
    return pos + 1


def basic(p, report, extended):
    for slot in ((1, 2, 4) if extended else (1, 2)):
        report["clients"].append(join(p, slot, slot != 2, lagged=slot == 2, size=(640, 360)))
    landing(p, 0)
    positions = ((71., 6.), (72., 7.)) if extended else ((70.5, 5.5), (72.5, 7.5))
    # No teleport, heal, reset or player velocity command for either rider after this initial placement.
    for name, (x, z) in reversed(tuple(zip(RIDERS, positions, strict=True))):
        p.send(f"tp {name} {x} 64 {z} 180 0")
        time.sleep(.9)
    rows = p.status()
    for name, xy in zip(RIDERS, positions, strict=True):
        body(rows[name], 64)
        check(tuple(float(rows[name][key]) for key in "xz") == xy, rows[name])
    for target in (2, 1, 0, 1, 2, 0):
        n = request(p, target)
        arrived(p, report, n, target)
    if extended:
        dispatch(p, report)


def hold(p, report, key, where, origin, target, reason):
    p.send(f"tp {WALKER} {where} 90 0")
    time.sleep(.55)
    n = request(p, target)
    p.wait("MULTI_OBSTACLE " + reason, n, 3)
    entries = report["holds"][key] = []
    for _ in range(4):
        time.sleep(.54)
        s = status(p)
        check(s["phase"] == "WAIT" and s["landing"] == str(origin) and s["blocked"] == reason, s)
        check(s["cross"] == str(origin == 2).lower(), s)
        ppl = p.status()
        body(ppl[WALKER], float(where.split()[1]))
        for name in RIDERS:
            body(ppl[name], heights(p.middle)[origin])
        entries.append(dict(state=s, walker=ppl[WALKER]))
    check(not any("MULTI_LOCK" in line or "MULTI_DEPART" in line for line in p.lines[n:]), key)
    p.send(f"tp {WALKER} 75.5 64 12.5 90 0")
    p.wait("MULTI_OBSTACLE NONE", n, 3)
    log("Released " + key)
    arrived(p, report, n, target)


def dispatch(p, report):
    for start, end in ((0, 2), (2, 0)):
        n = request(p, end)
        p.wait("MULTI_DEPART", n, 3)
        time.sleep(1.5)
        request(p, 1, "INSERTED")
        request(p, 1, "ALREADY")
        request(p, end, "ALREADY")
        pos = arrived(p, report, n, 1, waiting=True)
        check(status(p)["destination"] == str(end), "Destination discarded")
        arrived(p, report, pos, end)
    for start, end in ((0, 2), (2, 0)):
        n = request(p, end)
        p.wait("MULTI_DEPART", n, 3)
        if start == 0:
            p.wait("MULTI_CROSS", n, 23 if p.pulse else 10)
        else:
            for _ in range(100):
                if float(status(p)["deck"]) < 66:
                    break
                time.sleep(.1)
        request(p, 1, "QUEUED")
        request(p, 1, "ALREADY")
        pos = arrived(p, report, n, end, waiting=True)
        check(status(p)["destination"] == "1", "Late request discarded")
        arrived(p, report, pos, 1)
        arrived(p, report, request(p, end), end)

    hold(p, report, "lower", "71.5 64 8.5", 0, 1, "DOOR")
    hold(p, report, "middle", "68.8 66.5 6.5", 1, 2, "MID")
    hold(p, report, "below", "71.5 64 6.5", 2, 1, "PASSAGE")
    n = request(p, 2)
    p.wait("MULTI_LOCK from=1", n, 4)
    request(p, 1, "REOPENED")
    s = landing(p, 1)
    check(s["phase"] == "WAIT" and s["destination"] == "2", s)
    arrived(p, report, n, 2)
    check(sum("MULTI_LOCK" in line for line in p.lines[n:]) == 2, "Did not lock twice")
    hold(p, report, "upper", "71.5 68.5 8.5", 2, 0, "DOOR")


def run(label, middle, action, *, offline=False, skip_build=False, pulse=False, gantry=False):
    lab.prepare()
    if not skip_build:
        lab.build(offline)
    lab.deploy()
    report = dict(time_utc=datetime.now(timezone.utc).isoformat(), plugin_sha256=lab.digest(lab.PLUGIN),
                  multi_sha256=lab.digest(lab.MULTI), pack_sha1=lab.digest(lab.PACK, "sha1"),
                  client_sha1=vanilla.CLIENT, middle=middle, client2_delay_ms=250, passed=False,
                  pulse=pulse, clients=[], trips=[], holds={})
    if gantry:
        report["gantry_sha256"] = lab.digest(lab.GANTRY)
    try:
        with saved_stations(), delayed(250), Paper(label, gantry=gantry, multi=True,
                                                 middle=middle, pulse=pulse) as paper:
            action(paper, report)
        check(not any("MULTI emergency" in line or "ERROR]:" in line or "MULTI_ABORT" in line
                      for line in paper.lines), "Check " + label + ".log")
        report["passed"] = True
        log(f"PASS {label}: {len(report['trips'])} journeys, {len(report['holds'])} obstruction tests")
    finally:
        (RESULTS / f"{label}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--middle", type=float, choices=(66, 66.5), default=66.5)
    parser.add_argument("--short", action="store_true", help="Only the six direct legs. Writes a separate report.")
    parser.add_argument("--pulse", action="store_true", help="Pause three ticks between pushes on ascent.")
    args = parser.parse_args()
    name = "multi-half" if args.middle == 66.5 else "multi-integer"
    if args.pulse:
        name += "-pulse"
    run(name + ("-short" if args.short else ""), args.middle,
        lambda p, r: basic(p, r, not args.short and args.middle == 66.5),
        offline=args.offline, skip_build=args.skip_build, pulse=args.pulse)
