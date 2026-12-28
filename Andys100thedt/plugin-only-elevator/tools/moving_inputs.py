"""Count actual local upward impulses separately from automatic support motion."""
from __future__ import annotations

import csv
import io


def check(valid, name):
    if not valid:
        raise ValueError(name)


def evaluate(data, text, routes, pulse=False):
    def parse(raw):
        return list(csv.DictReader(io.StringIO(raw.decode())))

    samples = parse(data)
    check(all(70.29 <= float(p["x"]) <= 72.71 and abs(float(p["z"]) - 5.6) < .01 and
              p["passenger"] == "false" for p in samples), "Outside platform or strafe left its Z=5.6 reference")
    jumps = {"still": [], "up": [], "down": []}
    slides = []
    group = None
    labels = []
    for line in text.splitlines():
        tick, cmd, *args = line.split()
        t = int(tick)
        if cmd == "slate":
            labels.append(args[0])
            group = "still" if args[0] == "still" else ("down" if int(args[0][-1]) % 2 else "up")
        if cmd != "key":
            continue
        key, length = args
        rr = [p for p in samples if t < int(p["client_tick"]) <= t + int(length) + 5]
        check(len(rr) >= (4 if key == "jump" else 24), "Incomplete input observation")
        if key == "jump":
            check(length == "2" and group in jumps, line)
            jumps[group].append(round(max(float(p["vy"]) for p in rr), 6))
        else:
            check(length == "32" and key in ("left", "right"), line)
            x = [float(p["x"]) for p in rr]
            slides.append(round((max(x)-min(x)), 6))
    check(labels == ["still", *(f"leg{i}" for i in range(6))], labels)
    check(list(map(len, jumps.values())) == [3, 10, 10] and len(slides) == 4, "Missing key events")
    strikes = {k: sum(v > .25 for v in vs) for k, vs in jumps.items()}
    check(strikes["still"] == 3, "No standing jump control")
    by_server = []
    for k, raw in enumerate(routes):
        rr = [p for p in parse(raw) if p["player"] == "LiftObserver"]
        check(len(rr) == ((544 if pulse else 220) if k % 2 == 0 else 240), "Movement ticks")
        x = [float(p["x"]) for p in rr]
        check(min(x) >= 70.29 and max(x) <= 72.71 and all(abs(float(p["z"])-5.6) < .01 for p in rr),
              "Crossed a wall")
        check(all(p["riding"] == "false" and p["teleports"] == "0" and float(p["hp"]) == 20 for p in rr),
              "Observer health")
        check(abs(float(rr[-1]["y"]) - (68.5 if k % 2 == 0 else 64)) < .00005, rr[-1])
        result = dict(travel=round(max(x)-min(x), 6), peak_ping=max(int(p["ping"]) for p in rr),
                      above=round(max(float(p["y"])-float(p["deck"]) for p in rr), 6))
        if k < 2:
            # The full-traverse target can fail even on a healthy platform. Preserve that result.
            result["traverse_passed"] = max(x)-min(x) >= 2 and x[-1] < 70.5
        by_server.append(result)
    return dict(samples=len(samples), jumps=strikes, velocity=jumps, strafe_ranges=slides, server=by_server)


def perimeter(data, text, routes, pulse):
    """Count complete laps from actual successive corner visits, independent of the requested keys."""
    import math

    samples = list(csv.DictReader(io.StringIO(data.decode())))
    check(samples and all(r["passenger"] == "false" for r in samples), "Perimeter rider mounted")
    actions = [s.split() for s in text.splitlines()]
    check([a[2] for a in actions if a[1] == "slate"] == ["ascent", "descent"], "Missing direction cue")
    check(all(a[1] in ("hud", "look", "key", "record", "finish", "slate") for a in actions), "Input type")
    check(actions[-1][1] == "finish" and len(routes) == 2, "Incomplete lap test")
    corners = ((70.3, 5.3), (72.7, 5.3), (72.7, 7.7), (70.3, 7.7))
    result = []
    first, second = [int(a[0]) for a in actions if a[1] == "slate"]
    for ix, data in enumerate(routes):
        begin, end = (first, second) if ix == 0 else (second, int(actions[-1][0]))
        expected = 3 if pulse and ix == 0 else 1
        moves = [a for a in actions if a[1] == "key" and begin <= int(a[0]) < end]
        check([a[2:] for a in moves[::2]] == [[key, "32"] for key in ("right", "back", "left", "forward")]
              * expected, "Movement order")
        check([a[2:] for a in moves[1::2]] == [["jump", "2"]]*4*expected, "Jump order")
        jumps = []
        for side, jump in zip(moves[::2], moves[1::2], strict=True):
            tick = int(jump[0])
            check(0 < tick-int(side[0]) < 32, "Jump must overlap the side press")
            local = [float(p["vy"]) for p in samples if tick < int(p["client_tick"]) <= tick+7]
            check(len(local) >= 4, "Insufficient local jump readings")
            jumps.append(max(local) > .25)
        rr = [r for r in csv.DictReader(io.StringIO(data.decode())) if r["player"] == "LiftObserver"]
        check(len(rr) == (240 if ix else 544 if pulse else 220), "Incomplete server route")
        check(all(float(r["hp"]) == 20 and r["riding"] == "false" and r["teleports"] == "0" for r in rr), "State")
        check(abs(float(rr[-1]["y"])-(64 if ix else 68.5)) < 5e-5, "Landing")
        xy = [(float(r["x"]), float(r["z"])) for r in rr]
        check(all(70.2999 <= x <= 72.7001 and 5.2999 <= z <= 7.7001 for x, z in xy), "Outside walls")
        # A miss is informative. Keep the path and the incomplete lap count if present.
        hits = []
        for tick, pos in enumerate(xy):
            for corner, target in enumerate(corners):
                if math.dist(pos, target) < .15 and (not hits or hits[-1][0] != corner):
                    hits.append((corner, tick))
        sequence = "".join(str(i) for i, t in hits)
        laps = sum(sequence.startswith("01230", i) for i in range(len(sequence)))
        distance = sum(math.dist(x, y) for x, y in zip(xy, xy[1:]))
        result.append(dict(order=sequence, visits=[t for _, t in hits], laps=laps, requested=expected,
                           distance=round(distance, 5), jumps=sum(jumps), attempts=len(jumps),
                           peak_ping=max(int(r["ping"]) for r in rr)))
    return result
