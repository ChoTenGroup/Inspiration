"""Export or check M separately from the pre-existing A–F measurements. Offline checks need only Python."""
from __future__ import annotations

from collections import Counter
import csv
import hashlib
import io
import json
import math
import re
from zipfile import ZipFile

from evidence import BUILD, OBS, OUT, ROOT, EvidenceZip, read, require
from gantry_checks import audit as audit_f
from multi_checks import audit, heights
from moving_inputs import evaluate, perimeter

RAW = ROOT / "run/plugins/MultiStopLab/traces"
M_JAR = ROOT / "build/libs/MultiStopLab.jar"
M_ZIP = OUT / "multi.zip"
PILOT = OUT / "multi-pilot.zip"
MOTION_PILOT = OUT / "multi-motion-pilot.zip"
HALF, INTEGER = "multi-half", "multi-integer"
PRIMARY = (HALF, INTEGER)
HAND = ("buttons-half", "buttons-integer", "pickup", "shortcut")
FAULT = ("fault-reserve", "fault-passage", "fault-restart")
MOBILE = ("mobility-0", "mobility-250", "mobility-0-pulse", "mobility-250-pulse")
PERIMETER = tuple(name.replace("mobility-", "perimeter-") for name in MOBILE)
OBSERVED = HAND + MOBILE + PERIMETER
PULSE = ("multi-half-pulse", "multi-integer-pulse")
DELIVERY = tuple(name.replace("multi-", "delivery-") for name in PRIMARY + PULSE)
TESTS = (*PRIMARY, *PULSE, *HAND, *FAULT, *MOBILE, *DELIVERY, "together", *PERIMETER)
RIDERS = ("LiftTest1", "LiftTest2")
WALKER, OP = "LiftTest4", "LiftObserver"
STOCK = "net.minecraft.client.main.Main"
DIRECT = (2, 1, 0, 1, 2, 0)
EXTRA = (1, 2, 1, 0, 2, 1, 2, 0, 1, 0, 1, 2, 1, 2, 0)
BUTTONS = (1, 2, 1, 0, 2, 0, 1, 0, 2)
TRIPS = {HALF: DIRECT + EXTRA, INTEGER: DIRECT, "pickup": (1, 2, 0), "shortcut": (2, 1, 0), "together": (1, 2, 0),
         **{k: (1, 2, 1, 0, 2, 1, 2, 0, 1) for k in DELIVERY},
         **{k: (2, 0) * 3 for k in MOBILE}, PULSE[0]: DIRECT + EXTRA, PULSE[1]: DIRECT,
         **{k: (2, 0) for k in PERIMETER},
         "buttons-half": BUTTONS, "buttons-integer": BUTTONS,
         "fault-reserve": (2,), "fault-passage": (), "fault-restart": (2, 1, 0)}
INCLUDE = ("This server is running Paper version ", "LAB_READY version=", "JOIN Lift", "BODY Lift",
           "MULTI_", "MULTI phase=", "MULTI emergency", "Invalid support at ", "M_VERIFY_",
           "Teleported Lift", "Stopping the server")
BUTTON_LOG = ["car=0 x=70 to=1", "car=1 x=72 to=2", "car=2 x=72 to=1", "car=1 x=70 to=0",
              "car=0 x=72 to=2", "car=2 x=70 to=0", "hall=1 x=68 to=1", "hall=0 x=73 to=0", "hall=2 x=73 to=2"]


def serial(d):
    return (json.dumps(d, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode())))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scrub(data):
    # Keep endpoint roles and the existence of a server pack, omit addresses and generated IDs.
    b = re.sub(rb"server/00000000/[0-9a-f-]{36}", b"server/LiftLab", data)
    b = b.replace(b"127.0.0.1, ", b"loopback, ")
    require(not re.search(rb"[A-Za-z]:[\\/]|(?:[0-9a-f]{8}-[0-9a-f]{4}-){1}|127\.0\.0\.1|accessToken", b),
            "Unexpected private field in export")
    return b


def archive(label, z):
    r = read(label)
    require(r["multi_sha256"] == sha(M_JAR), (label, "Different M build"))

    def put(name, data):
        z.write_record(label + "/" + name, scrub(data))

    put("report.json", serial(r))
    lines = (BUILD / (label + ".log")).read_text(encoding="utf8").splitlines()
    keep = INCLUDE
    if label in DELIVERY:
        keep += ("Summoned new Barrel", "Barrel has the following entity data: ", "Modified entity data of Barrel")
    if label == "together":
        keep += ("GANTRY_READY", "GANTRY phase=", "F_DEPART", "F_DOCK", "F_CROSS", "F_LOCK",
                 "LAB ", "RUNTIME tagged=", "[LiftLab] DEPART ", "[LiftLab] PHASE ", "[LiftLab] TRACE ",
                 "POWER E ", "CALL E ", "emergency stop")
        for plugin, key in (("GantryLab", "gantry"), ("LiftLab", "hydraulic")):
            for entry in r[key]:
                file = entry["file"]
                put(file, (ROOT / "run/plugins" / plugin / "traces" / file).read_bytes())
    events = [s for s in lines if any(k in s for k in keep)]
    put("events.log", ("\n".join(events) + "\n").encode())
    for who in r["clients"]:
        name = who["name"] + ".txt"
        put(name, (BUILD / (label + "-" + name)).read_bytes())
    for t in r["trips"]:
        put(t["file"], (RAW / t["file"]).read_bytes())
        put("contacts/" + t["file"], (RAW.parent / "contacts" / t["file"]).read_bytes())
    if "interrupted" in r:
        name = r["interrupted"] + "-aborted.csv"
        put(name, (RAW / name).read_bytes())
        put("contacts/" + name, (RAW.parent / "contacts" / name).read_bytes())
    if label in OBSERVED:
        put("observer.csv", (OBS / (r["batch"] + ".csv")).read_bytes())
        put("input.txt", (BUILD / (label + "-input.txt")).read_bytes())


def person_list(label):
    if label in MOBILE + PERIMETER:
        return RIDERS[:1]
    if label.startswith("buttons"):
        return ()
    if label == "fault-restart":
        return (WALKER,)
    return (*RIDERS, WALKER) if label in (HALF, PULSE[0], "fault-passage", "together") else RIDERS


def assigned(label, index):
    if label == "together":
        return RIDERS[1:]
    if label in MOBILE + PERIMETER:
        return RIDERS[:1]
    if label.startswith("buttons"):
        return (OP,) if index < 6 else ()
    if label == "pickup" and index or label == "shortcut" and index == 2:
        return (*RIDERS, OP)
    return (WALKER,) if label == "fault-restart" else RIDERS


def validate_pilot():
    require(sha(MOTION_PILOT) == "f7881bb2cb2f5a0fb823de7fd97a33a0064795c015cd7db58e40879bf726eb58",
            "Movement pilot hash")
    with ZipFile(MOTION_PILOT) as z:
        require(z.testzip() is None, "Movement archive")
        straight = json.loads(z.read("mobility-0/mobility-0.json"))
        raw = evaluate(z.read("mobility-0/observer.csv"), z.read("mobility-0/mobility-0-input.txt").decode(),
                       [z.read("mobility-0/" + t["file"]) for t in straight["trips"]])
        require(raw == straight["motion"] and raw["jumps"]["up"] == 0 and
                not raw["server"][0]["traverse_passed"], "Direct movement control")
        delayed = json.loads(z.read("mobility-250/mobility-250.json"))
        require(not delayed["passed"] and delayed["multi_sha256"] == straight["multi_sha256"], "Lag control")
        trials = json.loads(z.read("trials/catalog.json"))
        for folder in ("mobility-250", "trials/replay", "trials/fme", "trials/slow4"):
            log = z.read(folder + "/events.log").decode()
            require("Occupied backing row 64" in log and "MULTI_ABORT" in log, folder)
            path, = [s for s in z.namelist() if s.startswith(folder+"/") and s.endswith("-aborted.csv")]
            rr = [p for p in rows(z.read(path)) if p["player"] == OP]
            require(float(rr[-1]["deck"]) - float(rr[-1]["y"]) > .9, folder)
            if folder == "trials/fme":
                require("M_CONTACT LiftObserver CLIPPED_INTO_BLOCK" in log, "Missing collision diagnosis")
        require(trials["replay"]["multi_sha256"] == straight["multi_sha256"], "Replay build")
        require("MULTI_DOCK" in z.read("trials/guard/events.log").decode(), "First working seam control")
    require(sha(PILOT) == "73769b03efead63836cf6491741fed0aa35ecf779578e85ab4a655ad1a93622c", "Pilot hash")
    with ZipFile(PILOT) as z:
        patch = z.read("cap.patch").decode()
        require("-            for (int y : new int[]{65, 66, 68})" in patch and
                "+            layer(68, Material.AIR);" in patch, "Pilot diff")
        for label in ("m-repro", "m-cap"):
            repaired = label == "m-cap"
            log = z.read(label + "/events.log").decode()
            r = json.loads(z.read(label + "/report.json"))
            require([c["main"] for c in r["clients"]] == [STOCK, STOCK], label)
            first, last = r["observations"][0], r["observations"][-1]
            for sample in (first, last):
                require(all(s in log for s in sample) and sample[2].endswith("100b"), sample)
            require(first[1].endswith("0b") and first[3].endswith("M_row_66_solid"), first)
            require(last[1].endswith("0b" if repaired else "1b") and
                    last[3].endswith("M_row_66_solid" if repaired else "M_row_66_air"), last)
            require(("Unlevel exchange at 66: 68.0 vs 67.0" in log) != repaired, label)
            if repaired:
                require("MULTI_DOCK M-21" in log and log.count("y=66.00000") >= 2, "Repaired landing")


def clients(z, label, report, log):
    require(tuple(c["name"] for c in report["clients"]) == person_list(label), label)
    for c in report["clients"]:
        name = c["name"]
        delayed = name == "LiftTest2"
        receipt = z.read(f"{label}/{name}.txt").decode()
        expected = "vanilla" if delayed else "vanilla, server/LiftLab"
        require(c["main"] == STOCK and c["resources"] == expected and "Backend library: LWJGL" in receipt, c)
        require(receipt.rsplit("Reloading ResourceManager: ", 1)[-1].splitlines()[0] == expected, label)
        require("Connecting to loopback, " + ("25674" if delayed else "25672") in receipt, label)
        require(log.count(f"JOIN {name} protocol=776 brand=vanilla") == 1, (label, name))
    require(("JOIN LiftObserver " in log) == (label in OBSERVED), label)
    require(report["client2_delay_ms"] == 250, label)


def docked(log, trip, mid):
    stem = trip["file"][:-4]
    a, b = trip["start"], trip["end"]
    depart = f"MULTI_DEPART {stem} from={a} to={trip['planned']}"
    dock = f"MULTI_DOCK {stem} floor={b} y={heights(mid)[b]} teleports=0"
    require(log.count(depart) == log.count(dock) == 1, stem)
    _, _, segment = log.partition(depart)
    moving, _, after = segment.partition(dock)
    require(after and all(k not in moving for k in ("Teleported ", "MULTI_TELEPORT", "MULTI_DEPART",
                                                     "MULTI_DOCK", "MULTI_ABORT")), stem)
    door = after.split("MULTI_DEPART", 1)[0].split("M_VERIFY_no_shells", 1)
    require(len(door) == 2 and f"floor={b} destination=" in door[0] and f"landing={b} middle=" in door[0], stem)
    for key in ("gate_0", "gate_2", "gate_1", "sides", "controls", "column_70", "column_71", "column_72"):
        require(f"M_VERIFY_at_{b}_{key}" in door[0], (stem, key))
    cross = re.findall(r"MULTI_CROSS tick=(\d+) y=67.0", moving)
    require(cross == ([] if trip["cross"] is None else [str(trip["cross"])]), stem)
    diversion = re.findall(r"MULTI_REQUEST to=1 INSERTED phase=MOVE t=(\d+)", moving)
    require(diversion == ([] if trip["changed"] is None else [str(trip["changed"])]), stem)
    return moving


def dispatch(report, log):
    trips = report["trips"]
    require([i for i, t in enumerate(trips) if t["changed"] is not None] == [6, 8], "Diversions")
    require([i for i, t in enumerate(trips) if t["waiting"]] == [6, 8, 10, 13], "Continuation")
    require(log.count(" ALREADY phase=MOVE ") == 6 and log.count(" REOPENED phase=WAIT") == 1, "Repeat calls")
    late = re.findall(r"MULTI_REQUEST to=1 QUEUED phase=MOVE t=(\d+) next=(\d) queue=\[1\]", log)
    require(len(late) == 2 and [a for _, a in late] == ["2", "0"] and
            int(late[0][0]) > (274 if report.get("pulse") else 94) and int(late[1][0]) > 81, late)
    s = log.split("MULTI_DOCK " + trips[18]["file"][:-4])[1].split("MULTI_DEPART " + trips[19]["file"][:-4])[0]
    require(s.count("MULTI_LOCK from=1") == 2 and "REOPENED" in s.split("MULTI_LOCK from=1")[1], "Reopen")
    conditions = {"lower": (0, "DOOR", 64), "middle": (1, "MID", 66.5),
                  "below": (2, "PASSAGE", 64), "upper": (2, "DOOR", 68.5)}
    require(report["holds"].keys() == conditions.keys(), "Holds")
    start = log
    for key, (floor, obstacle, y) in conditions.items():
        start = start.partition("MULTI_OBSTACLE " + obstacle)[2]
        region, _, start = start.partition("MULTI_OBSTACLE NONE")
        require(len(report["holds"][key]) == 4 and region.count("blocked=" + obstacle) >= 4 and
                start and "MULTI_DEPART" not in region and "MULTI_LOCK" not in region, key)
        for sample in report["holds"][key]:
            state, walker = sample["state"], sample["walker"]
            require(state["landing"] == str(floor) and state["phase"] == "WAIT" and
                    state["blocked"] == obstacle and state["cross"] == str(floor == 2).lower(), key)
            require(float(walker["y"]) == y and float(walker["hp"]) == 20 and walker["riding"] == "false", key)
    return [int(t) for t, _ in late]


def check_together(z, report, log):
    baseline = json.loads((OUT / "run.json").read_bytes())
    require(report["gantry_sha256"] == baseline["gantry"]["gantry_sha256"], "Unexpected F build")
    require("GANTRY_READY" in log and "emergency stop" not in log and log.count("Teleported Lift") == 3, "All bays")
    require(all(len(report[k]) == 2 for k in ("gantry", "hydraulic", "concurrent")), "Round trip")
    marks = ["DEPART E-0-", "POWER E false", "MULTI_REQUEST to=1 INSERTED", "PHASE E OPEN floor=1",
             "CALL E to=0 NO_POWER", "POWER E true", "DEPART E-1-", "PHASE E OPEN floor=0"]
    section = log
    for token in marks:
        _, found, section = section.partition(token)
        require(found, token)
    files = []
    for i, active in enumerate(report["concurrent"]):
        require(all(active[key]["phase"] == "RUN" and active[key]["gates"] == "true,true" for key in "ABCDE")
                and all(active[key]["phase"] == "MOVE" and active[key]["landing"] == "-1" for key in "FM"), i)
        for name in (*RIDERS, WALKER):
            check = active[name]
            require(check["riding"] == check["modified"] == "false" and float(check["hp"]) == 20, name)
        for key in "ABCDE":
            require(log.count(f"[LiftLab] DEPART {key}-{i}-") == 1, key)
        require(all(f"LAB {key} phase=RUN floor={i}" in log for key in "ABCDE"), i)
        for key in ("GANTRY", "MULTI"):
            require(f"{key} phase=MOVE floor={i * (2 if key == 'MULTI' else 1)}" in log, key)
        f = report["gantry"][i]
        name = f["file"]
        require(name.startswith(f"F-{i}-") and "F_DOCK " + name[:-4] in log, name)
        require(audit_f(z.read("together/" + name), name, (WALKER,)) == f, name)
        files.append(name)
        e = report["hydraulic"][i]
        name = e["file"]
        require(name.startswith(f"E-{i}-") and "TRACE " + name[:-4] + " complete" in log, name)
        rr = rows(z.read("together/" + name))
        require([int(s["tick"]) for s in rr] == list(range((146, 148)[i])), name)
        require(all(s["bay"] == "E" and s["player"] == RIDERS[0] and s["speed"] == "SLOW" and
                    s["teleports"] == s["impulses"] == "0" and s["mounted"] == "false" and
                    float(s["health"]) == 20 and float(s["x"]) == 25.5 and float(s["z"]) == .5 for s in rr), name)
        require(all(float(rr[-1][k]) == (68.5, 64)[i] for k in ("deck", "cargo", "y")), name)
        require(e["riders"][RIDERS[0]]["landed"] == float(rr[-1]["y"]), name)
        files.append(name)
    require("RUNTIME tagged=243 scenery=243" in section and "MULTI_DEPART M-20-" in log, "Return")
    return files


def check_delivery(report, log, cutoff):
    trips = report["trips"]
    require([i for i, t in enumerate(trips) if t["waiting"]] == [0, 2, 4, 7], "Stops with next destination")
    require([t["changed"] for t in trips] == [cutoff, None, 81, None, None, None, None, None, None], "Cutoffs")
    expected = []
    for i, limit in zip((0, 2, 4, 7), (cutoff, 81, cutoff + 1, 82), strict=True):
        t = trips[i]
        first = 2 - t["start"]
        stop, other = (1, first) if i < 4 else (first, 1)
        require(t["planned"] == first and t["end"] == stop and trips[i+1]["end"] == other, t)
        answer = "INSERTED" if i < 4 else "QUEUED"
        line = f"to=1 {answer} phase=MOVE t={limit} next={stop} queue=[{other}]"
        leg = log.split("MULTI_DEPART " + t["file"][:-4], 1)[1].split("MULTI_DOCK ", 1)[0]
        require(leg.count("MULTI_REQUEST " + line) == 1, line)
        expected.append(line)
    require(report["calls"] == expected and log.count("MULTI_REQUEST to=1 ") == 4, report["calls"])
    uid, tag, recipient = (report[k] for k in ("shipment", "tag", "recipient"))
    require(re.fullmatch(r"\[I; -?\d+, -?\d+, -?\d+, -?\d+\]", uid) and re.fullmatch(r"west_\d+", tag), tag)
    require(log.count("Summoned new Barrel") == log.count("Modified entity data of Barrel") == 1, tag)
    require(recipient in RIDERS and log.count("M_VERIFY_delivery_") == log.count("M_VERIFY_collected") == 1, tag)
    require("M_VERIFY_delivery_" + recipient in log.split("Modified entity data of Barrel")[1] and
            "MULTI_DOCK" not in log.split("Modified entity data of Barrel")[1], tag)
    require("Teleported " not in log.split("Summoned new Barrel")[1] and "MULTI_TELEPORT" not in log, tag)
    data = log.split("Summoned new Barrel")[1].split("Modified entity data of Barrel")[0]
    samples = report["samples"]
    values = re.findall(r"Barrel has the following entity data: (.+)", data)
    require(len(values) == 4 * len(samples) and len(samples) > 90, tag)
    prev = -1
    for i, point in enumerate(samples):
        identity, stack, age, pos = values[4*i:4*i+4]
        require(identity == uid and f'm_freight: "{tag}"' in stack and 'id: "minecraft:barrel"' in stack and
                "count: 3" in stack, stack)
        xyz = [float(v.removesuffix("d")) for v in pos[1:-1].split(", ")]
        require(xyz == [71.5, point["y"], 6.5] and 63.999 <= xyz[1] <= 68.501, pos)
        require(age == str(point["age"]) + "s" and point["age"] > prev, point)
        prev = point["age"]
    require(samples[0]["leg"] == 0 and samples[0]["y"] == 64, samples[0])
    require([s["leg"] for s in samples[1:]] == sorted(s["leg"] for s in samples[1:]) and
            set(s["leg"] for s in samples[1:]) == set(range(1, 10)), tag)
    levels = heights(report["middle"])
    for k, trip in enumerate(trips, 1):
        group = [s for s in samples if s["leg"] == k]
        a, b = [levels[trip[q]] for q in ("start", "end")]
        require(len(group) >= 10 and any(min(a, b) < s["y"] < max(a, b) for s in group), k)
        require(group[-1]["phase"] == ("WAIT" if trip["waiting"] else "OPEN") and
                group[-1]["y"] == group[-1]["deck"] == b and group[-1]["t"] == trip["ticks"], k)
        require(all((cur["y"]-before["y"])*(b-a) >= -1e-5 for before, cur in zip(group, group[1:])), k)
    return dict(calls=[cutoff, 81, cutoff+1, 82], samples=len(samples), recipient=recipient, age=prev)


def check_walk(z, label, report, log):
    points = rows(z.read(label + "/observer.csv"))
    commands = z.read(label + "/input.txt").decode().splitlines()
    require(all(s.split()[1] in ("record", "hud", "burst", "pan", "look", "slate", "shot", "cut", "key",
                                  "use", "finish") for s in commands), label)
    require(commands[-1].endswith(" finish") and sum(" record " in s for s in commands) == 1, commands[-1])
    require(len(points) >= 800 and all(p["passenger"] == "false" for p in points), label)
    require(log.count("Teleported LiftObserver") == 1 and "MULTI_TELEPORT" not in log, label)
    require(log.count("Teleported Lift") == 1 + len(report["clients"]), label)
    actions = re.findall("MULTI_BUTTON (.*)", log)
    expect = BUTTON_LOG if label.startswith("buttons") else (
        ["hall=1 x=68 to=1", "car=2 x=70 to=0"] if label == "pickup" else ["car=1 x=70 to=0"])
    require(actions == expect and sum(s.endswith(" use") for s in commands) == len(expect), (label, actions))
    distances = []
    for a, b in zip(points, points[1:]):
        dt = int(b["client_tick"]) - int(a["client_tick"])
        require(dt > 0, label)
        distances.append((math.hypot(float(b["x"])-float(a["x"]), float(b["z"])-float(a["z"]))/dt,
                          abs(float(b["y"])-float(a["y"]))/dt, dt))
    h, v, step = map(max, zip(*distances))
    require(h < .36 and v < .6, (label, h, v))
    require(report["movement"] == dict(samples=len(points), max_horizontal=round(h, 6), max_vertical=round(v, 6),
            ticks=int(points[-1]["client_tick"])-int(points[0]["client_tick"]), longest_step=step), label)
    idx = 0
    stops = report["stops"]
    # Independently locate each of the logged server waypoints in chronological client samples.
    for key, at in stops.items():
        require(at["hp"] == 20, (label, key))
        idx = next((i for i in range(idx, len(points)) if all(abs(float(points[i][k])-at[k]) < .02
                    for k in "xyz")), -1)
        require(idx >= 0, (label, key, at))
    if label.startswith("buttons"):
        for origin in (0, 2):
            require(stops[f"exit_{origin}"]["x"] < 69 and stops[f"exit_{origin}"]["y"] == 66.5 and
                    stops[f"reenter_{origin}"]["x"] > 70 and stops[f"reenter_{origin}"]["y"] == report["middle"],
                    (label, origin))
        require(stops["back"]["z"] == 5.3 and stops["ladder"]["y"] == 68.5 and
                any(s.endswith("key forward 62") for s in commands), label)
        return {}
    if label == "pickup":
        hold = report["door_hold"]
        require(hold["remaining"] == "24" and hold["blocked"] == "MID" and hold["landing"] == "1", label)
        require("MULTI_OBSTACLE MID" in log and stops["door"]["y"] == 66.5 and 69 < stops["door"]["x"] < 70 and
                stops["bridge"]["y"] == 68.5 and stops["return"]["y"] == 64, label)
        if "chapters" in report:
            start = next(int(s.split()[0]) for s in commands if " burst " in s) + 1
            end = next(int(s.split()[0]) for s in commands if s.endswith(" cut"))
            require(report["frames"] == end - start and report["captured"] >= (end-start)*.45, label)
            require(report["chapters"] == {s.split()[2]: (int(s.split()[0])-start)/20 for s in commands
                                            if " slate " in s}, "Chapters")
    else:
        require(all("M_VERIFY_" + key in log for key in ("west_above", "west_locked", "west_only")), label)
        require(all(log.count("M_VERIFY_clear_" + str(x)) == 2 for x in range(69, 74)), label)
        require(report["hold"]["blocked"] == "PASSAGE" and report["hold"]["remaining"] == "24" and
                report["hold"]["cross"] == "true" and "MULTI_REQUEST to=1 QUEUED phase=MOVE" in log, label)
        a, b = stops["lower"], stops["upper"]
        require(a["y"] == 64 and b["y"] == 66.5 and abs(a["x"]-b["x"]) < .24 and
                abs(a["z"]-b["z"]) < .24 and stops["east"]["x"] > 74, label)
        inside = [row for row in rows(z.read(label + "/" + report["trips"][0]["file"]))
                  if row["player"] == OP and 70 <= float(row["x"]) < 73]
        require(len(inside) > 12 and inside[0]["forward"] == "true" and
                all(float(t["y"]) == 64 and float(t["deck"]) >= 67 and t["cross"] == "true" for t in inside), label)
        require(report["under"] == dict(tick=int(inside[0]["tick"]), deck=float(inside[0]["deck"]),
                                        samples=len(inside)) and float(inside[0]["deck"]) < 68.5, label)
    errors = {}
    for key in ("remote1", "remote2"):
        diff = sorted(abs(float(p["m_deck"])-float(p[key])) for p in points if math.isfinite(float(p[key]))
                      and math.isfinite(float(p["m_deck"])))
        require(len(diff) >= len(points) * .95, (label, key, len(diff), len(points)))
        errors[key] = dict(samples=len(diff), max_gap=round(max(diff), 6),
                           p95_gap=round(diff[math.ceil(len(diff)*.95)-1], 6))
    return errors


def check_fault(z, label, r, log):
    if label == "fault-restart":
        initial = r["restored"]
        require(initial["phase"] == "OPEN" and initial["landing"] == initial["floor"] == "0" and
                initial["shells"] == "0" and initial["cross"] == "false", initial)
        return
    rising = label == "fault-passage"
    stem = r["interrupted"]
    require(stem.startswith("M-02-" if rising else "M-21-"), stem)
    require(log.count("MULTI emergency stop") == 1 and "Invalid support at 66/6" in log, label)
    before, _, after = log.partition("MULTI emergency stop")
    require("MULTI_TELEPORT" not in before and "MULTI_DEPART " + stem in before, label)
    require("MULTI_DOCK" not in after and "MULTI_DEPART" not in after and
            re.search("MULTI_ABORT " + stem + r"-.+ teleports=2", after), label)
    require(sorted(re.findall(r"MULTI_TELEPORT (\w+)", after)) == list(RIDERS), label)
    require(after.count("M_VERIFY_no_shells") == 2 and after.count(" FAULT phase=FAULT") == 3, label)
    require(len(r["after"]) == 3, label)
    samples = rows(z.read(f"{label}/{stem}-aborted.csv"))
    for name in RIDERS:
        rr = [t for t in samples if t["player"] == name]
        require([int(t["tick"]) for t in rr] == list(range(len(rr))) and len(rr) >= 24, label)
        require(all(t["riding"] == "false" and t["teleports"] == "0" and float(t["hp"]) == 20
                    and t["landing"] == "-1" for t in rr), label)
        key = "base" if rising else "reserve"
        require(rr[-1][key] == "66" and rr[-1]["cross"] == str(rising).lower(), stem)
    for i, sample in enumerate([r["before"], *r["after"]]):
        state = sample["state"]
        require(state["landing"] == "-1" and state["cross"] == str(rising).lower(), state)
        if i:
            require(state["phase"] == "FAULT" and state["queue"] == "[]" and state["destination"] == "-1"
                    and state["shells"] == "0" and float(state["deck"]) == 68.5, state)
        else:
            require(state["phase"] == "MOVE" and state["shells"] == ("9" if rising else "18"), state)
            require(state["queue"] == ("[1]" if rising else "[0]"), state)
        for name in person_list(label):
            actor = sample["people"][name]
            x, y, z0 = [float(actor[k]) for k in "xyz"]
            require(actor["riding"] == actor["modified"] == "false" and float(actor["hp"]) == 20, actor)
            if name == WALKER:
                require((x, y, z0) == (71.5, 64, 6.5), actor)
            elif i:
                require(y == 64 and z0 >= 12, actor)
            else:
                require(y >= 67 and 70 <= x < 73 and 5 <= z0 < 8, actor)


def contacts(z, label, file):
    trace = rows(z.read(f"{label}/{file}"))
    history = {int(p["tick"]): float(p["deck"]) for p in trace}
    steps = rows(z.read(f"{label}/contacts/{file}"))
    accept = 0
    for event in steps:
        n = int(event["elapsed"])
        require(n in history or n == len(history), (file, n))
        if event["matched"] == "false":
            continue
        require(event["matched"] == "true" and event["reason"] == "CLIPPED_INTO_BLOCK" and
                int(file[2]) < int(file[3]) and n > 0, (file, event))
        x, y, zz, tx, ty, tz, start, end = (float(event[k]) for k in
                ("x", "y", "z", "to_x", "to_y", "to_z", "oldest", "latest"))
        require(abs(history[n-1] - end) < 1e-6 and abs(history[max(0, n-10)] - start) < 1e-6, event)
        require(70.299999 <= min(x, tx) <= max(x, tx) <= 72.700001 and
                5.299999 <= min(zz, tz) <= max(zz, tz) <= 7.700001, event)
        require(math.hypot(x-tx, zz-tz) <= .320001 and abs(y-ty) <= .180001 and
                end-.450001 <= y <= end+.200001 and max(start-.000081, end-.420001) <= ty <= end+.000081, event)
        require(any(abs((1-math.cos(p*math.pi/100))/2 - ty%1) <= .000081 for p in range(101)), event)
        accept += 1
    return Counter(accepted=accept, unchanged=len(steps)-accept)


def audit_group(z, label, base):
    r = json.loads(z.read(label + "/report.json"))
    log = z.read(label + "/events.log").decode()
    mid = 66. if "integer" in label or label in FAULT else 66.5
    pulse = label.endswith("-pulse")
    cutoff = (213 if mid == 66 else 274) if pulse else (69 if mid == 66 else 94)
    require(r["passed"] and all(r[k] == base[k] for k in ("multi_sha256", "plugin_sha256",
                                                           "pack_sha1", "client_sha1")), label)
    require(r["middle"] == mid and r.get("pulse", False) == pulse and
            f"MULTI_READY floors=64,{mid},68.5 cutoff={cutoff},81 pulse={str(pulse).lower()}" in log,
            (label, "Landing geometry"))
    require("running Paper version 26.2-133-" in log and "LAB_READY version=26.2" in log and
            "Stopping the server" in log, label)
    clients(z, label, r, log)
    require(tuple(t["end"] for t in r["trips"]) == TRIPS[label], label)
    require(log.count("MULTI_DOCK M-") == len(r["trips"]) and
            log.count("MULTI_DEPART M-") == len(r["trips"]) + int(label in FAULT[:2]), label)
    require([t["file"][:-4] for t in r["trips"]] == re.findall(r"MULTI_DOCK (M-\d\d-\d+)", log), label)
    stops = Counter()
    decisions = Counter(accepted=0, unchanged=0)
    samples = Counter()
    gaps = {}
    last = 0
    for i, t in enumerate(r["trips"]):
        file = t["file"]
        people = assigned(label, i)
        recalc = audit(z.read(f"{label}/{file}"), file, mid, people, pulse)
        decisions.update(contacts(z, label, file))
        require(recalc == t and last == t["start"], (label, file, "Different route"))
        last = t["end"]
        docked(log, t, mid)
        for name in people:
            d = t["riders"][name]
            samples[name] += d["samples"]
            stops[name] += 1
            gaps[name] = max(gaps.get(name, 0), d["max_gap"])
            if name == "LiftTest2":
                require(d["peak_ping"] >= 200, (label, name, d["peak_ping"]))
    if label in PRIMARY + PULSE + DELIVERY:
        for name in RIDERS:
            require(len({(t["riders"][name]["x"], t["riders"][name]["z"]) for t in r["trips"]}) == 1, label)
            require(log.count("Teleported " + name + " ") == 1, (label, name, "Reposition"))
        require(all(f"BODY {name} " in log for name in RIDERS), label)
    if label not in FAULT[:2]:
        require("MULTI emergency" not in log and "MULTI_ABORT" not in log and "MULTI_TELEPORT" not in log, label)
    entry = dict(middle=mid, pulse=pulse, contacts=dict(decisions), journeys=len(r["trips"]),
                 rides=dict(stops), samples=dict(samples),
                 peak_gaps=gaps, routes=[t["file"] for t in r["trips"]])
    if label in (HALF, PULSE[0]):
        entry["late"] = dispatch(r, log)
        entry["early"] = [r["trips"][i]["changed"] for i in (6, 8)]
    if label in DELIVERY:
        entry["delivery"] = check_delivery(r, log, cutoff)
    if label == "together":
        entry["other_bays"] = check_together(z, r, log)
    if label in HAND:
        entry["seen"] = check_walk(z, label, r, log)
        if "video" in r:
            entry.update({k: r[k] for k in ("video", "video_sha256", "captured", "frames", "chapters")})
    if label in FAULT:
        check_fault(z, label, r, log)
        if "interrupted" in r:
            entry["interrupted_contacts"] = dict(contacts(z, label, r["interrupted"] + "-aborted.csv"))
    if label in MOBILE + PERIMETER:
        key, calc = ("motion", evaluate) if label in MOBILE else ("loops", perimeter)
        local = z.read(label + "/observer.csv")
        traces = [z.read(f"{label}/{t['file']}") for t in r["trips"]]
        motion = calc(local, z.read(label + "/input.txt").decode(), traces, pulse)
        require(motion == r[key] and r["observer_rtt_ms"] == int(label.split("-")[1]), label)
        require(log.count("Teleported Lift") == 2 and log.count("Teleported LiftObserver") == 1, label)
        server = motion["server"] if label in MOBILE else motion
        require(all((int(a["peak_ping"]) >= 200) == ("250" in label) for a in server), label)
        entry[key] = motion
        if label in PERIMETER:
            require(all(abs(float(p["yaw"])) == 180 and float(p["pitch"]) == 4 for p in rows(local)),
                    (label, "View drift"))
            # Compare client impulses to independently observed departures from the moving deck.
            # Keep both counts. A rejected or low jump may register on only one side.
            entry["clearance"] = []
            for trace in traces:
                gaps = [float(p["y"]) - float(p["deck"]) for p in rows(trace) if p["player"] == OP]
                entry["clearance"].append(dict(peak=round(max(gaps), 6), low=round(min(gaps), 6),
                                               above_08=sum(a <= .8 < b for a, b in zip(gaps, gaps[1:]))))
    return entry


def plot_leg(z, label, trip, cargo=()):
    trace = rows(z.read(f"{label}/{trip['file']}"))
    first, second = [[r for r in trace if r["player"] == name] for name in RIDERS]
    return dict(source=trip["file"], motion=trip["motion"], cross=trip["cross"],
                deck=[float(r["deck"]) for r in first],
                feet=[[float(r["y"]) for r in who] for who in (first, second)],
                active=[int(r["base"]) for r in first], standby=[int(r["reserve"]) for r in first],
                cargo=[[s["t"], round(s["y"], 6)] for s in cargo])


def timetable(z):
    # Exact boundary calls use their own measured passenger and freight data.
    # At other times the browser recombines direct legs using the dispatch rule.
    data = {}
    for label in PRIMARY + PULSE:
        report = json.loads(z.read(label + "/report.json"))
        mid = report["middle"]
        pulse = report["pulse"]
        key = f"{mid:g}" + ("p" if pulse else "")
        routes = {}
        for trip in report["trips"][:6]:
            leg = f"{trip['start']}{trip['end']}"
            routes[leg] = plot_leg(z, label, trip)
        limit = (213 if mid == 66 else 274) if pulse else (69 if mid == 66 else 94)
        name = label.replace("multi-", "delivery-")
        delivery = json.loads(z.read(name + "/report.json"))
        matched = {}
        for i in (0, 2, 4, 7):
            start = delivery["trips"][i]["start"]
            stamp = int(delivery["calls"][len(matched)].split(" t=")[1].split()[0])
            pair = []
            for idx in (i, i+1):
                leg = delivery["trips"][idx]
                cargo = [s for s in delivery["samples"] if s["leg"] == idx + 1]
                sample = plot_leg(z, name, leg, cargo)
                expected = routes[f"{leg['start']}{leg['end']}"]
                for field in ("deck", "motion", "cross", "active", "standby"):
                    require(sample[field] == expected[field], (name, field, idx))
                pair.append(sample)
            matched[f"{start}-{stamp}"] = pair
        data[key] = dict(limit=[limit, 81], routes=routes, matched=matched)
    return data


def validate(data, reference):
    validate_pilot()
    meta = {k: reference[k] for k in ("multi_sha256", "plugin_sha256", "pack_sha1", "client_sha1", "paper_sha256")}
    meta.update(multi_zip_sha256=hashlib.sha256(data).hexdigest(), pilot_sha256=sha(PILOT),
                motion_pilot_sha256=sha(MOTION_PILOT))
    main = json.loads((OUT / "run.json").read_bytes())
    require(all(reference[k] == main[k] for k in ("plugin_sha256", "pack_sha1", "client_sha1", "paper_sha256")),
            "Different lab build")
    with ZipFile(io.BytesIO(data)) as z:
        require(z.testzip() is None and len(set(z.namelist())) == len(z.namelist()), "Damaged M archive")
        meta["runs"] = {label: audit_group(z, label, meta) for label in TESTS}
        expected = set()
        for label, session in meta["runs"].items():
            names = [*session["routes"], "report.json", "events.log", *(k+".txt" for k in person_list(label))]
            names += ["contacts/" + k for k in session["routes"]]
            names += session.get("other_bays", [])
            if label in OBSERVED:
                names += ["observer.csv", "input.txt"]
            if label in FAULT[:2]:
                names.append(json.loads(z.read(label+"/report.json"))["interrupted"] + "-aborted.csv")
                names.append("contacts/" + names[-1])
            expected.update(label+"/"+name for name in names)
        require(expected == set(z.namelist()), "Unexpected or missing M files")
        for path in z.namelist():
            original = z.read(path)
            require(original == scrub(original), path)
        charts = timetable(z)
    primary = [meta["runs"][k] for k in PRIMARY + PULSE]
    meta["primary"] = dict(journeys=sum(s["journeys"] for s in primary),
                           rides=sum(sum(s["rides"].values()) for s in primary),
                           samples=sum(sum(s["samples"].values()) for s in primary),
                           peak_gaps={k: max(s["peak_gaps"][k] for s in primary) for k in RIDERS})
    return meta, charts


def check_multi(build=False):
    meta = json.loads((OUT / "multi.json").read_bytes())
    measured, compare = validate(M_ZIP.read_bytes(), meta)
    require(measured == meta, "M summary, checksums or counts differ")
    js = (OUT / "schedule.js").read_text(encoding="utf8").strip()
    require(json.loads(js.removeprefix("const schedule = ").removesuffix(";")) == compare, "M series differ")
    if build:
        require(sha(M_JAR) == meta["multi_sha256"], "Different MultiStopLab.jar")
        with ZipFile(M_JAR) as jar:
            require(jar.testzip() is None and b"MultiStopLab" in jar.read("plugin.yml"), "M descriptor")
            require(all("/multi/" in p for p in jar.namelist() if p.endswith(".class")), "Mixed source sets")
    p = meta["primary"]
    print(f"M: {p['journeys']} stock trips, {p['rides']} rides, {p['samples']} samples. "
          "Two heights, diversions, controls, pickup, crossing, movement, faults and recovery.")
    print("M deliveries: 4 additional stock runs, 36 legs, 16 boundary calls, 4 stacks collected.")


def photos():
    from PIL import Image
    for name in ("front_half", "steps", "pickup", "top", "travel_half", "under", "wait", "shortcut",
                 "panel_2_integer", "bridge_half"):
        with Image.open(OBS / f"screenshots/m_{name}.png") as photo:
            require(photo.size == (960, 540), name)
            photo.convert("RGB").save(OUT.parent / f"images/m_{name}.webp", quality=91, method=6)


def export():
    buf = io.BytesIO()
    with EvidenceZip(buf, "w") as z:
        for label in TESTS:
            archive(label, z)
    reference = json.loads((OUT / "run.json").read_bytes())
    reference["multi_sha256"] = sha(M_JAR)
    require(sha(ROOT / "run/paper.jar") == reference["paper_sha256"], "Paper build changed")
    meta, compare = validate(buf.getvalue(), reference)
    photos()
    M_ZIP.write_bytes(buf.getvalue())
    (OUT / "multi.json").write_text(serial(meta).decode(), encoding="utf8", newline="\r\n")
    js = json.dumps(compare, separators=(",", ":"))
    (OUT / "schedule.js").write_text("const schedule = " + js + ";\n", encoding="utf8", newline="\r\n")
    check_multi(True)


if __name__ == "__main__":
    export()
