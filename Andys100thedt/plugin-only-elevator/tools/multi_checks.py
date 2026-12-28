"""Re-evaluate the physical route, doors and every assigned M passenger from the Java trace."""
from __future__ import annotations

import csv
import io
import math
import re


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def heights(mid):
    return [64., float(mid), 68.5]


def route(start, end, mid, pulse=False):
    """Derive row ranges and timing independently, in half-block units."""
    a, b = [int(2 * heights(mid)[k]) for k in (start, end)]
    up = b > a
    rows = list(range(min(a, b)//2 - 1, (max(a, b)+1)//2 - 1))
    if not up:
        rows.reverse()
    clock = []
    for i, row in enumerate(rows):
        low, high = 2 * (row+1), 2 * (row+2)
        steps = (min(max(a, b), high) - max(min(a, b), low)) * (52 if up and pulse else 16)
        warm = 1 if i else 4 if a == low else 24
        hold = 27 if i == len(rows) - 1 else 7
        reserve = row-1 if not up and i < len(rows)-1 else 0
        for t in range(-warm, steps+hold+1):
            clock.append((row, reserve, a/2 if not i and t < 0 else 0))
    return clock


def audit(data, file, mid, riders, pulse=False):
    samples = list(csv.DictReader(io.StringIO(data.decode())))
    require(samples and len(riders) == len(set(riders)) and re.fullmatch(r"M-[012]{2}-\d+\.csv", file), file)
    require(list(samples[0]) == ("tick phase from to deck raw cap base reserve shells cross landing teleports "
                                 "player x y z hp ping riding forward").split(), (file, "header"))
    actors = list(dict.fromkeys(r["player"] for r in samples))
    start, planned = (int(i) for i in file.split("-")[1])
    end = int(samples[-1]["to"])
    changes = list(dict.fromkeys(int(r["to"]) for r in samples))
    require(changes == ([end] if planned == end else [planned, 1]), (file, changes))
    if end != planned:
        require(abs(start - planned) == 2 and end == 1, file)
    timetable = route(start, end, mid, pulse)
    motion = len(timetable)
    n = motion + 8
    require(len(samples) == n * len(actors), (file, len(samples), actors, n))
    require(set(riders).issubset(actors), (file, actors, riders))
    by_actor = {person: [r for r in samples if r["player"] == person] for person in actors}
    line = by_actor[actors[0]]
    require(len(line) == n, file)
    deck = [float(r["deck"]) for r in line]
    y = heights(mid)
    changed = next((int(r["tick"]) for r in line if int(r["to"]) != planned), None)
    if changed is not None:
        limit = (69 if mid == 66 else 94) if start == 0 else 81
        if start == 0 and pulse:
            limit += int((mid - 64) * 72)
        require(0 < changed <= limit and planned == 2 - start and end == 1, (file, changed, limit))
    require(deck[0] == y[start] and deck[-1] == y[end], file)
    require(all(-1e-6 <= (b-a)*(1 if end > start else -1) <= .063 for a, b in zip(deck, deck[1:])), file)
    for t, r in enumerate(line):
        require(int(r["to"]) == (planned if changed is None or t < changed else end), (file, t, "retarget"))
        require(int(r["tick"]) == t and int(r["from"]) == start and r["teleports"] == "0", (file, t))
        require(int(r["landing"]) == (end if t == n-1 else -1), (file, t, "door"))
        crossing = end == 2 and (t >= motion or int(r["base"]) >= 66)
        require(r["cross"] == str(crossing).lower() and (not crossing or deck[t] >= 67), (file, t))
        require(r["phase"] == ("MOVE" if t < motion else "LEVEL") if t < n-1 else
                r["phase"] in ("WAIT", "OPEN"), (file, t, r["phase"]))
        if t < motion:
            base, reserve, cap = timetable[t]
            require((int(r["base"]), int(r["reserve"]), float(r["cap"])) == (base, reserve, cap), (file, t, r))
            require(int(r["shells"]) == (18 if reserve else 9), (file, t))
            if t and line[t-1]["base"] != r["base"]:
                require(deck[t-1] == deck[t], (file, t, "exchange"))
        else:
            require(r["base"] == r["reserve"] == r["shells"] == "0", (file, t))
        if float(r["cap"]):
            require(float(r["raw"]) <= deck[t] and deck[t] == y[start], (file, t))
        else:
            require(float(r["raw"]) == deck[t], (file, t))
            if t and float(line[t-1]["cap"]):
                require(deck[t-1] == deck[t], (file, t, "cover handoff"))
    result = dict(file=file, start=start, planned=planned, end=end, motion=motion, ticks=n,
                  changed=changed,
                  cross=next((int(r["tick"]) for r in line if r["cross"] == "true"), None),
                  waiting=line[-1]["phase"] == "WAIT", riders={})
    for person, rr in by_actor.items():
        require(len(rr) == n and all(list(r.values())[:13] == list(line[i].values())[:13]
                                     for i, r in enumerate(rr)), (file, person, "clock"))
        if not person:
            require(not riders and len(actors) == 1, (file, "missing actor"))
            continue
        require(all(float(r["hp"]) == 20 and r["riding"] == "false" for r in rr), (file, person))
        if person not in riders:
            continue
        require(all(r["x"] == rr[0]["x"] and r["z"] == rr[0]["z"] for r in rr), (file, person, "drift"))
        require(70 <= float(rr[0]["x"]) < 73 and 5 <= float(rr[0]["z"]) < 8, (file, person))
        feet = [float(r["y"]) for r in rr]
        require(math.isclose(feet[0], y[start], abs_tol=.00005) and
                math.isclose(feet[-1], y[end], abs_tol=.00005), (file, person, feet[0], feet[-1]))
        result["riders"][person] = dict(x=float(rr[0]["x"]), z=float(rr[0]["z"]), samples=n,
                                          max_gap=round(max(abs(a-b) for a, b in zip(deck, feet)), 6),
                                          peak_ping=max(int(r["ping"]) for r in rr), landed=feet[-1])
    return result
