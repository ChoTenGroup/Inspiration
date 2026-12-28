"""Export compact, reproducible evidence. Uses only local logs, never a live server or launcher."""
from __future__ import annotations

import csv
import io
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import hashlib

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build/verification"
RAW = ROOT / "run/plugins/LiftLab/traces"
OBS = ROOT / ".local/Observer"
OUT = ROOT / "docs/evidence"
LABELS = ("stock", "stock-120ms", "stock-250ms", "mixed")
SIDE = ("side0", "side250")
SPEEDS = ("NORMAL", "SLOW", "PULSE")
INPUTS = ("taps", "held")
FREIGHT_SLOTS = (1, 2, 4, 5)
ROUND = 2 * (4 + len(SPEEDS))
BASE = ("time_utc", "plugin_sha256", "pack_sha1", "client_sha1", "paper_sha256", "asset_index_sha1",
        "libraries_verified", "protocol", "mc", "scenery")
METRICS = ("samples", "transfers", "impulses", "mounted_ticks", "max_gap", "p95_gap",
           "max_horizontal", "max_ping", "health", "landed")


def require(test, message):
    if not test:
        raise ValueError(message)


def series_id(bay, start, speed):
    require(speed in SPEEDS and (bay == "E" or speed == "NORMAL"), (bay, speed))
    return f"{bay}{start}" + (speed.lower() if speed != "NORMAL" else "")


def scenario(label, cycle):
    return label if cycle == 0 else f"{label}-round{cycle+1}"


class EvidenceZip(ZipFile):
    """Fixed timestamps keep the exported archive identical on repeated exports."""

    def write_record(self, name, data):
        info = ZipInfo(name)
        info.create_system = 0
        self.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def read(label):
    d = json.loads((BUILD / f"{label}.json").read_bytes())
    require(d["passed"], f"{label} has not passed.")
    require(d["plugin_sha256"] == hashlib.sha256((ROOT / "build/libs/LiftLab.jar").read_bytes()).hexdigest(),
            f"{label} is from a different build")
    return d


def compress(trip, data):
    rows = list(csv.DictReader(io.StringIO(data.decode())))
    a, b = [[r for r in rows if r["player"] == p] for p in ("LiftTest1", "LiftTest2")]
    require(len(a) == len(b) == trip["riders"]["LiftTest1"]["samples"], "Incomplete trace")

    def series(records, field):
        return [float(r[field]) for r in records]

    def events(records, field):
        old, ticks = 0, []
        for i, row in enumerate(records):
            now = int(row[field])
            if now > old:
                ticks.extend([i] * (now - old))
            old = now
        return ticks

    d = dict(file=trip["file"], deck=series(a, "deck"), people=[])
    for rr in (a, b):
        d["people"].append(dict(y=series(rr, "y"), tp=events(rr, "teleports"),
                                push=events(rr, "impulses"), seated=sum(r["mounted"] == "true" for r in rr),
                                ping=max(int(r["ping"]) for r in rr),
                                landed=float(trip["riders"][rr[0]["player"]]["landed"])))
    if trip["bay"] == "E":
        d.update(ram=series(a, "ram"), cargo=series(a, "cargo"), backing=[int(r["backing"]) for r in a])
    return d


def compress_side(name, data):
    """Never align separate runs by frame number. Remote positions use the observer's time base."""
    rows = list(csv.DictReader(io.StringIO(data.decode())))
    start = int(rows[0]["client_tick"])

    def series(field):
        return [float(r[field]) for r in rows]

    return dict(file=name, deck=series("e_deck"), clock=[int(r["client_tick"]) - start for r in rows],
                people=[dict(y=series(k)) for k in ("remote1", "remote2")])


def add_circuit(archive, proof):
    tour = read("route")
    proof["route"] = tour["movement"]
    archive.write_record("route/report.json", (BUILD / "route.json").read_bytes())
    archive.write_record("route/input.txt", (BUILD / "route-input.txt").read_bytes())
    archive.write_record("route/circuit.csv", (OBS / "circuit.csv").read_bytes())
    for key in ("up", "down"):
        name = tour[key]["file"]
        archive.write_record("route/" + name, (RAW / name).read_bytes())
    trial = read("recovery")
    proof["recovery"] = {k: trial[k] for k in ("reset", "emergency", "interrupted", "restored", "base_cells")}
    archive.write_record("recovery/report.json", (BUILD / "recovery.json").read_bytes())
    for key in (*trial["reset"], trial["emergency"], trial["interrupted"]):
        archive.write_record(f"recovery/{key}.csv", (RAW / (key + ".csv")).read_bytes())
    name = trial["next_trip"]["file"]
    archive.write_record("recovery/" + name, (RAW / name).read_bytes())


def add_freight(archive, proof):
    test = read("freight")
    require(len(test["trips"]) == 13 and len(test["clients"]) == 4, "Need a complete freight shift")
    proof["freight"] = dict(legs=len(test["trips"]), clients=test["clients"], recipient=test["recipient"],
                            item_samples=len(test["samples"]), client2_delay_ms=test["client2_delay_ms"])
    archive.write_record("freight/report.json", (BUILD / "freight.json").read_bytes())
    for trip in test["trips"]:
        name = trip["file"]
        archive.write_record("freight/" + name, (RAW / name).read_bytes())


def route_map(data):
    """Project the recorded walk onto the plan in docs/images. Keep corners and turns within 0.06 blocks."""
    points = [(490 + 14 * float(r["x"]), 176 + 14 * float(r["z"]), float(r["y"]))
              for r in csv.DictReader(io.StringIO(data.decode()))]
    climb = next(i for i, p in enumerate(points) if p[2] > 64.005) - 1
    west = next(i for i, p in enumerate(points) if p[2] >= 68.99)
    boarding = max(i for i, p in enumerate(points) if p[2] >= 68.49)
    home = next(i for i, p in enumerate(points) if i > boarding and p[2] <= 64.005)

    def simplify(path):
        x, y, _ = path[0]
        dx, dy = path[-1][0] - x, path[-1][1] - y

        def distance(p):
            a, b = p[0] - x, p[1] - y
            t = min(1, max(0, (a * dx + b * dy) / (dx * dx + dy * dy or 1)))
            return math.hypot(a - t * dx, b - t * dy)

        far, k = max((distance(p), i) for i, p in enumerate(path))
        if far < .8:
            return [path[0], path[-1]]
        return simplify(path[:k+1])[:-1] + simplify(path[k:])

    plan = OUT.parent / "images/circuit.svg"
    text = plan.read_text(encoding="utf8")
    arrows = []
    for key, a, b in (("out", 0, climb), ("climb", climb, west), ("upper", west, boarding),
                      ("home", home, len(points)-1)):
        vertices = simplify(points[a:b+1])
        path = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y, _ in vertices)
        text, changes = re.subn(f'(<path id="{key}" [^>]+ d=")[^"]*', r"\g<1>" + path, text)
        require(changes == 1, key)
        if key == "climb":
            continue
        # Indicate direction on long, straight sections, away from the car and station names.
        color = "#b6551c" if key == "upper" else "#086f71"
        spans = [(x, y, u-x, v-y) for (x, y, _), (u, v, _) in zip(vertices, vertices[1:])]
        for x, y, dx, dy in spans:
            length = math.hypot(dx, dy)
            valve = key == "upper" and min(x, x + dx) > 860 and length > 70
            if length < 185 and not valve:
                continue
            # The two walks to and from the valve overlap on the plan.
            for f in ((.315,) if valve else (.20, .75) if length > 480 else (.5,)):
                angle = math.degrees(math.atan2(dy, dx))
                move = f"translate({x+dx*f:.1f} {y+dy*f:.1f}) rotate({angle:.1f})"
                arrows.append(f'<path d="M8 0L-6 7V-7Z" transform="{move}" fill="{color}"/>')
    text = re.sub('<g id="directions">.*?</g>', '<g id="directions">' + "".join(arrows) + '</g>', text)
    plan.write_text(text, encoding="utf8", newline="\n")


def gantry(proof):
    from gantry_checks import section
    build = hashlib.sha256((ROOT / "build/libs/GantryLab.jar").read_bytes()).hexdigest()
    pilot = hashlib.sha256((OUT / "gantry-pilot.zip").read_bytes()).hexdigest()
    records = ROOT / "run/plugins/GantryLab/traces"
    with EvidenceZip(OUT / "gantry.tmp", "w") as archive:
        for label in ("gantry", "traverse", "overhead"):
            result = read(label)
            require(result["gantry_sha256"] == build, "Re-run F with the matching build")
            require(result["pack_sha1"] == proof["pack_sha1"] and result["client_sha1"] == proof["client_sha1"],
                    "Wrong F environment")
            archive.write_record(label + "/report.json", (BUILD / (label + ".json")).read_bytes())
            for trip in result["trips"] + result.get("controls", []):
                name = trip["file"]
                archive.write_record(label + "/" + name, (records / name).read_bytes())
            for person in result["clients"]:
                name = person["name"] + ".txt"
                archive.write_record(label + "/" + name, (BUILD / (label + "-" + name)).read_bytes())
            if label == "traverse":
                scene = [section((records / row["file"]).read_bytes(), row["file"]) for row in result["trips"]]
                (OUT / "crossing.js").write_text("const crossingData = " +
                        json.dumps(scene, allow_nan=False, separators=(",", ":")) + ";\n", encoding="utf8")
                archive.write_record(label + "/input.txt", (BUILD / "traverse-input.txt").read_bytes())
                archive.write_record(label + "/pedestrian.csv", (OBS / (result["batch"] + ".csv")).read_bytes())
            fields = ("[GantryLab]", "GANTRY phase=", "BODY Lift", "JOIN Lift", "Teleported Lift",
                      "F_clear_", "Summoned new Brick", "Killed Brick", "Paper version 26.2", "Stopping the server")
            sources = [(label, "events.log")]
            if label == "overhead":
                sources.append(("overhead-restart", "restart.log"))
                fields += ("F_physical_", "Teleported Shulker", "Missing, turned or uneven support", "停机检修")
                receipt = BUILD / "overhead-restart-LiftTest4.txt"
                archive.write_record("overhead/restart-LiftTest4.txt", receipt.read_bytes())
            for source, target in sources:
                log = (BUILD / (source + ".log")).read_text(encoding="utf8").splitlines()
                keep = [line for line in log if any(value in line for value in fields)]
                archive.write_record(label + "/" + target, ("\n".join(keep) + "\n").encode())
    (OUT / "gantry.tmp").replace(OUT / "gantry.zip")
    proof["gantry"] = dict(gantry_sha256=build, pilot_sha256=pilot,
                           traces_sha256=hashlib.sha256((OUT / "gantry.zip").read_bytes()).hexdigest())


def export():
    OUT.mkdir(parents=True, exist_ok=True)
    base = read("stock")
    proof = {k: base[k] for k in BASE}
    proof["checks"] = base["checks"]
    proof["runs"] = {}
    chart = {}
    extra = ("walk-all", "walk-motion-250ms", *("walk-" + label for label in INPUTS), "drop")
    reports = {label: read(label) for label in (*LABELS, *SIDE, *extra)}
    require(len(base["checks"]) == 12, "Use --extended for the main run")
    require(len(base["trips"]) == 3 * ROUND, "Use --cycles 3 for the main run")
    for label in LABELS:
        require(len(reports[label]["trips"]) == ROUND * (3 if label == "stock" else 1), "Need complete runs")
    with EvidenceZip(OUT / "traces.tmp", "w") as archive, \
            (OUT / "trips.tmp").open("w", encoding="utf8", newline="") as out:
        t = csv.writer(out, lineterminator="\n")
        t.writerow(["scenario", "file", "bay", "from", "speed", "player", *METRICS, "cargo_end", "max_cargo_ram_gap"])
        for label in LABELS:
            report = reports[label]
            require(all(base[k] == report[k] for k in BASE[1:]), f"Environment changed in {label}")
            proof["runs"][label] = dict(time=report["time_utc"], trips=len(report["trips"]),
                                       clients=report["clients"], extra_rtt_ms=report["client2_delay_ms"])
            for index, trip in enumerate(report["trips"]):
                name, bay, start = trip["file"], trip["bay"], trip["from"]
                data = (RAW / name).read_bytes()
                archive.write_record(f"{label}/{name}", data)
                key = series_id(bay, start, trip["speed"])
                group = chart.setdefault(scenario(label, index // ROUND), {})
                require(key not in group, f"Duplicate {key} in one cycle")
                group[key] = compress(trip, data)
                for player, m in trip["riders"].items():
                    t.writerow([label, name, bay, start, trip["speed"], player, *(m[k] for k in METRICS),
                                trip.get("cargo_end", ""), trip.get("max_cargo_ram_gap", "")])
            require(all(len(group) == ROUND for group in chart.values()), "Need both directions and every speed of E")
        for label in ("walk-all", "walk-motion-250ms"):
            result = reports[label]
            archive.write_record(f"observer/{label}.json", json.dumps(result, indent=2).encode())
            for value in result.values():
                if not isinstance(value, dict) or "trace" not in value:
                    continue
                for key, folder in (("trace", RAW), ("client", OBS)):
                    archive.write_record(f"observer/{value[key]}", (folder / value[key]).read_bytes())
        archive.write_record("observer/e_late.csv", (OBS / "e_late.csv").read_bytes())
        proof["input_trials"] = {}
        for label in INPUTS:
            test_name = "walk-" + label
            trials = reports[test_name]["trials"]
            require(len(trials) == 6 * (1 + len(SPEEDS)), "Need 6 input trials in each condition")
            archive.write_record(label + "/trials.json", (BUILD / (test_name + ".json")).read_bytes())
            archive.write_record(label + "/input.txt", (BUILD / (test_name + "-input.txt")).read_bytes())
            proof["input_trials"][label] = {}
            for speed in ("IDLE", *SPEEDS):
                group = [row for row in trials if row["speed"] == speed]
                proof["input_trials"][label][speed] = dict(dx=[row["delta_x"] for row in group],
                                                          jumps=sum(row["jump_response"] for row in group))
            for test in trials:
                archive.write_record(label + "/" + test["client"], (OBS / test["client"]).read_bytes())
                if "trace" in test:
                    archive.write_record(label + "/" + test["trace"], (RAW / test["trace"]).read_bytes())
        proof["side_view"] = {}
        for label in SIDE:
            result = reports[label]
            chart[label] = {}
            archive.write_record(f"side/{label}.json", json.dumps(result, indent=2).encode())
            proof["side_view"][label] = [dict(speed=r["speed"], start=r["from"], **r["side"])
                                         for r in result["trips"]]
            for row in result["trips"]:
                name, seen = row["file"], row["side"]["observations"]
                observations = (OBS / seen).read_bytes()
                key = series_id("E", row["from"], row["speed"])
                chart[label][key] = compress_side(seen, observations)
                archive.write_record(f"side/{name}", (RAW / name).read_bytes())
                archive.write_record(f"side/{seen}", observations)
            require(len(chart[label]) == 2 * len(SPEEDS), "Need every E profile for the side view")
        drops = reports["drop"]
        proof["drop"] = [{k: v for k, v in drop.items() if k != "samples"} for drop in drops["drops"]]
        archive.write_record("drop/readings.json", (BUILD / "drop.json").read_bytes())
        for drop in drops["drops"]:
            archive.write_record("drop/" + drop["trace"], (RAW / drop["trace"]).read_bytes())
        add_circuit(archive, proof)
        add_freight(archive, proof)
        additional = ("recovery", "recovery-restart", "route", "freight")
        for label in (*LABELS, "stock-restart", *extra, *SIDE, *additional):
            if label in (*LABELS, "drop", *SIDE, *additional):
                for slot in {"route": (1,), "freight": FREIGHT_SLOTS}.get(label, (1, 2)):
                    name = f"{label}-LiftTest{slot}.txt"
                    archive.write_record("clients/" + name, (BUILD / name).read_bytes())
            lines = (BUILD / f"{label}.log").read_text(encoding="utf8").splitlines()
            fields = (
                "[LiftLab]", "LAB ", "BODY Lift", "RUNTIME ", "Paper version 26.2", "Teleported Lift",
                "LiftTest2 left the game", "Successfully filled 2 block(s)", "plinth-clear-",
                "Killed Shulker", "IllegalStateException: Ram removed", "Stopping the server")
            if label == "freight":
                fields += ("Summoned new Barrel", "Barrel has the following entity data:", "Modified entity data of Barrel",
                           "lift_freight_", "Removed 3 item")
            selected = [line for line in lines if any(text in line for text in fields)]
            archive.write_record(f"console/{label}.log", ("\n".join(selected) + "\n").encode())
    (OUT / "traces.tmp").replace(OUT / "traces.zip")
    (OUT / "trips.tmp").replace(OUT / "trips.csv")
    for label in ("traces", "pilots", "support", "precision"):
        proof[label + "_sha256"] = hashlib.sha256((OUT / (label + ".zip")).read_bytes()).hexdigest()
    gantry(proof)
    (OUT / "run.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf8")
    (OUT / "series.js").write_text("const records = " +
                                   json.dumps(chart, allow_nan=False, separators=(",", ":")) + ";\n", encoding="utf8")
    route_map((OBS / "circuit.csv").read_bytes())


def photos():
    from PIL import Image
    pictures = ROOT / "docs/images"
    pictures.mkdir(parents=True, exist_ok=True)
    for name, width in {"eastmoving": 1100, "hallwide": 960, "oldshaft": 640, "valve": 640,
                        "catwalk": 880, "inside": 640, "side0_riders": 960, "gantry_open": 880,
                        "gantry_closed": 640, "gantry_below": 640, "gantry_front": 640}.items():
        src = OBS / "screenshots" / (name + ".png")
        img = Image.open(src).convert("RGB")
        img.thumbnail((width, width), Image.Resampling.LANCZOS)
        img.save(pictures / (name + ".webp"), "WEBP", quality=83, method=6)


if __name__ == "__main__":
    export()
    photos()
