"""Audit one F journey from its raw server CSV. Shared by the live and offline checks."""
from __future__ import annotations

import csv
import io
import math


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def parse(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf8"))))


def section(data, file):
    """The three actors in a single server-side recording, projected along the Z axis."""
    rows = parse(data)
    a, b, walk = [[r for r in rows if r["player"] == name] for name in ("LiftTest1", "LiftTest2", "LiftObserver")]
    require(len(a) == len(b) == len(walk) and len(a) in (220, 240), file)
    for i, group in enumerate(zip(a, b, walk, strict=True)):
        require(all(int(r["tick"]) == i and r["phase"] == a[i]["phase"] and r["deck"] == a[i]["deck"]
                    and r["cross"] == a[i]["cross"] for r in group), (file, i))
    return dict(file=file, deck=[float(r["deck"]) for r in a], base=[int(r["base"]) for r in a],
                reserve=[int(r["reserve"]) for r in a], cross=[int(r["cross"] == "true") for r in a],
                landing=[int(r["landing"]) for r in a],
                riders=[dict(x=float(rr[0]["x"]), y=[float(r["y"]) for r in rr]) for rr in (a, b)],
                walk=[[float(r["x"]), float(r["y"])] for r in walk])


def audit(data, file, riders):
    rows = parse(data)
    up = file.startswith("F-0-")
    target = 68.5 if up else 64
    motion = 212 if up else 232
    opening = motion + 7
    result = dict(file=file, riders={})
    require(rows, "No one in the observation room")
    for name in riders or [rows[0]["player"]]:
        line = [r for r in rows if r["player"] == name]
        require([int(r["tick"]) for r in line] == list(range(opening + 1)), (file, name, len(line)))
        deck = [float(r["deck"]) for r in line]
        require(deck[0] == (64 if up else 68.5) and deck[-1] == target, file)
        require(all(0 <= (b - a) * (1 if up else -1) <= .063 for a, b in zip(deck, deck[1:])), file)
        if not up:
            require(deck[204:210] == [64.003938] * 6 and all(y == 64 for y in deck[210:]),
                    (file, "terminal hold"))
        stages = []
        for t, r in enumerate(line):
            base, reserve = int(r["base"]), int(r["reserve"])
            require(r["phase"] == ("MOVE" if t < motion else "SETTLE" if t < opening else "OPEN"), (file, t))
            require(int(r["landing"]) == (-1 if t < opening else int(up)), (file, t, "gate"))
            require(r["cross"] == str(up and t >= 126).lower(), (file, t, "passage"))
            if t < motion:
                if not stages or stages[-1] != base:
                    if stages:
                        require(deck[t] == deck[t-1], (file, t, "uneven handoff"))
                    stages.append(base)
                require(reserve == (base - 1 if not up and base > 63 else 0), (file, t, "reserve"))
                require(int(r["shells"]) == (18 if reserve else 9), (file, t, "shells"))
                if r["cross"] == "true":
                    require(base >= 66 and not reserve and deck[t] >= 67, (file, t, "clearance"))
            else:
                require(int(r["shells"]) == base == reserve == 0, (file, t, "leak"))
            require(r["riding"] == "false" and float(r["hp"]) == 20, (file, t, "body"))
            require((r["x"], r["z"]) == (line[0]["x"], line[0]["z"]), (file, t, "drift"))
        require(stages == (list(range(63, 68)) if up else list(range(67, 62, -1))), (file, stages))
        if not riders:
            continue
        require(math.isclose(float(line[-1]["y"]), target, abs_tol=.00005), (file, line[-1]))
        gaps = [abs(float(r["y"]) - y) for r, y in zip(line, deck)]
        result["riders"][name] = dict(x=float(line[0]["x"]), z=float(line[0]["z"]), samples=len(line),
                                      max_gap=round(max(gaps), 6), peak_ping=max(int(r["ping"]) for r in line),
                                      landed=float(line[-1]["y"]), health=float(line[-1]["hp"]))
    return result
