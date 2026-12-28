"""Check the published evidence without a game installation, network or extra Python packages."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
import math
import struct
from zipfile import ZipFile

from evidence import (FREIGHT_SLOTS, INPUTS, LABELS, OUT, ROOT, ROUND, SIDE, SPEEDS,
                      compress, compress_side, require, scenario, series_id)
from gantry_checks import audit, section
from multi_archive import check_multi


def rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf8"))))


def digest(path, expected):
    with path.open("rb") as file:
        actual = hashlib.file_digest(file, "sha1" if len(expected) == 40 else "sha256").hexdigest()
    require(actual == expected, f"Checksum mismatch for {path}")


def gaps(values):
    a = sorted(abs(v) for v in values)
    return {"max": round(a[-1], 6), "p95": round(a[math.ceil(.95 * len(a)) - 1], 6)}


def plinth(samples, file):
    direction = 1 if samples[0]["from"] == "0" else -1
    tops = [int(s["backing"]) for s in samples]
    require(set(tops) == set(range(64, 69)), (file, "missing plinth level"))
    require(all(b <= float(s["ram"]) + 1e-6 for b, s in zip(tops, samples)), (file, "leading plinth"))
    for i, (a, b) in enumerate(zip(tops, tops[1:]), 1):
        require(b - a in (0, direction), (file, "plinth step", i))
        if b > a:
            require(b <= min(float(samples[i][k]) for k in ("cargo", "y")), (file, "occupied plinth", i))


def measured(z, meta, data):
    seen = set()
    count = Counter()
    table = rows((OUT / "trips.csv").read_bytes())
    index = {(r["file"], r["player"]): r for r in table}
    require(len(table) == len(index), "Duplicate rider in a trip")
    total = 0
    for label in LABELS:
        runs = meta["runs"][label]
        files = list(dict.fromkeys(r["file"] for r in table if r["scenario"] == label))
        console = z.read(f"console/{label}.log").decode()
        cycles = 3 if label == "stock" else 1
        require(len(files) == runs["trips"] == cycles * ROUND, label)
        for sequence, file in enumerate(files):
            raw = z.read(label + "/" + file)
            line = rows(raw)
            bay, start, _ = file.split("-")
            speed = line[0]["speed"]
            key = series_id(bay, start, speed)
            source = scenario(label, sequence // ROUND)
            require(key in data[source] and (source, key) not in seen, key)
            expected = {"E1": 121, "E0slow": 146, "E1slow": 148, "E0pulse": 205, "E1pulse": 148}.get(key, 85)
            goal = 64 if start == "1" else 69 if bay == "A" else 68.5
            # The trip CSV ends as the doors START to open. Validate arrival at full opening.
            after = console.split("TRACE " + file[:-4] + " complete", 1)[1]
            docked = after.split("RUNTIME tagged=", 1)[0]
            require(f"PHASE {bay} OPEN floor={1-int(start)}" in docked, file)
            moving = console.split("DEPART " + file[:-4] + " people=2", 1)[1].split("TRACE " + file[:-4], 1)[0]
            require(f"LAB {bay} phase=RUN floor={start} power=true gates=true,true" in moving, (file, "locks"))
            gates = "false,true" if start == "1" else "true,false"
            require(f"LAB {bay} phase=OPEN floor={1-int(start)} power=true gates={gates}" in docked, file)
            require(len(line) == expected * 2, file)
            total += len(line)
            for person in ("LiftTest1", "LiftTest2"):
                rr = [r for r in line if r["player"] == person]
                summary = index[file, person]
                require((label, bay, start, speed) == tuple(summary[k] for k in ("scenario", "bay", "from", "speed")), file)
                require([int(r["tick"]) for r in rr] == list(range(expected)), file)
                require(int(summary["samples"]) == expected and float(summary["landed"]) == goal, file)
                require(all(float(r["health"]) == float(summary["health"]) == 20 for r in rr), file)
                require(all(r["speed"] == speed and r["bay"] == bay and r["from"] == start for r in rr), file)
                final = docked.split("BODY " + person + " ", 1)[1].splitlines()[0]
                body = dict(entry.split("=", 1) for entry in final.split())
                require(float(body["y"]) == goal and float(body["hp"]) == 20, (file, body))
                require(body["modified"] == body["riding"] == "false" and float(body["gravity"]) == .08, file)
                gaps = sorted(abs(float(r["y"]) - float(r["deck"])) for r in rr)
                require(round(max(gaps), 6) == float(summary["max_gap"]), file)
                require(round(gaps[math.ceil(.95 * expected)-1], 6) == float(summary["p95_gap"]), file)
                require(summary["transfers"] == rr[-1]["teleports"] and summary["impulses"] == rr[-1]["impulses"], file)
                corrections, pushes = int(summary["transfers"]), int(summary["impulses"])
                if bay in "AB":
                    require((corrections, pushes) == (1, 0), file)
                if bay == "A":
                    require([int(r["teleports"]) for r in rr] == [int(i >= 36) for i in range(expected)], file)
                if bay == "C":
                    steps = 9 if start == "0" else 0
                    require(0 <= pushes <= steps and 0 <= corrections <= steps, file)
                if bay == "D":
                    require(pushes == 1 and 0 <= corrections <= 1, file)
                mounted = sum(r["mounted"] == "true" for r in rr)
                require(int(summary["mounted_ticks"]) == mounted == (74 if bay == "B" else 0), file)
                require(int(summary["max_ping"]) == max(int(r["ping"]) for r in rr), file)
                drift = [math.hypot(float(r["x"]) - float(rr[0]["x"]), float(r["z"]) - float(rr[0]["z"]))
                         for r in rr]
                require(round(max(drift), 6) == float(summary["max_horizontal"]) < .025, file)
                if bay == "E":
                    plinth(rr, file)
                    require(all(r["teleports"] == r["impulses"] == "0" and float(r["gravity"]) == .08 for r in rr), file)
                    require(float(summary["cargo_end"]) == float(rr[-1]["cargo"]) == goal, file)
                    require(all(math.isfinite(float(r[k])) for r in rr for k in ("cargo", "ram")), file)
                    distance = max(abs(float(r["ram"]) - float(r["cargo"])) for r in rr)
                    require(round(distance, 6) == float(summary["max_cargo_ram_gap"]), file)
            trip = dict(file=file, bay=bay, riders={k: {"samples": expected, "landed": float(index[file, k]["landed"])}
                                                   for k in ("LiftTest1", "LiftTest2")})
            require(compress(trip, raw) == data[source][key], "Chart mismatch for " + file)
            seen.add((source, key))
            count[label, key] += 1
        require(len(data[label]) == ROUND and all(count[label, k] == cycles for k in data[label]), label)
    require(len(seen) == 6 * ROUND and len(table) == 2 * len(seen), "Incomplete comparison")
    print(f"{len(table)//2} trips, {len(table)} riders, {total} samples, {len(seen)} server series")


def clients(z, meta):
    for label in (*LABELS, *SIDE, "drop", "recovery", "recovery-restart", "route", "freight"):
        console = z.read(f"console/{label}.log").decode()
        for i in {"route": (1,), "freight": FREIGHT_SLOTS}.get(label, (1, 2)):
            name = f"LiftTest{i}"
            log = z.read(f"clients/{label}-{name}.txt").decode()
            host = "25674" if i == 2 and label in ("stock-120ms", "stock-250ms", "side250", "freight") else "25672"
            require("Connecting to 127.0.0.1, " + host in log, (label, name))
            require(f"JOIN {name} protocol=776 brand=vanilla" in console, (label, name))
            pack = "vanilla, server/00000000/" in log
            require(pack == ((label, i) not in {("mixed", 2), ("freight", 4)}), (label, name, "pack"))
            if label == "freight":
                record = meta["freight"]["clients"][FREIGHT_SLOTS.index(i)]
                require(record["name"] == name and record["main"] == "net.minecraft.client.main.Main", record)
                require("Reloading ResourceManager: " + record["resources"] in log, record)
            if label in LABELS:
                record = meta["runs"][label]["clients"][i-1]
                require(record["name"] == name and record["main"] == "net.minecraft.client.main.Main", record)
                require("Reloading ResourceManager: " + record["resources"] in log, record)
    require(len(set(meta["checks"])) == 12, "Missing interlock tests")
    stock = z.read("console/stock.log").decode()
    last = [r["file"] for r in rows((OUT / "trips.csv").read_bytes()) if r["scenario"] == "stock"][-1]
    extra = stock.split("TRACE " + last[:-4] + " complete", 1)[1]
    parallel = extra.split("TRACE A-", 1)[0]
    require(all("DEPART " + bay + "-0-" in parallel for bay in "ABCDE"), "Five concurrent departures")
    require(parallel.count("phase=RUN floor=0 power=true gates=true,true") >= 5, "Parallel gate lock")
    for token in ("pending=true blocked=true", "OBSTRUCTION E", "CALL E to=1 NO_POWER", "CALL E to=1 ALREADY",
                  "CALL E to=0 QUEUED", "CALL E to=1 QUEUED", "modified=true", "LiftTest2 left the game",
                  "VALVE E false", "breaker=true valve=false"):
        require(token in extra, token)
    restart = z.read("console/stock-restart.log").decode()
    for token in ("LAB E phase=OPEN floor=1 power=false", "breaker=true valve=false", "breaker=false valve=true",
                  "LAB E phase=OPEN floor=1 power=true", f"tagged={meta['scenery']} scenery={meta['scenery']}"):
        require(token in restart, token)
    print("Client startup excerpts, protocol, pack acceptance and controller/restart events verified")


def auxiliary(z, meta, data):
    drops = json.loads(z.read("drop/readings.json"))
    require(drops["passed"] and drops["plugin_sha256"] == meta["plugin_sha256"], "drop build")
    release_log = z.read("console/drop.log").decode()
    require(len(drops["drops"]) == release_log.count("Successfully filled 2 block(s)") == 6, "Release count")
    pairings = set()
    for trial in drops["drops"]:
        pairings.add((trial["speed"], trial["inside"]))
        require(not rows(z.read("drop/" + trial["trace"])), trial["trace"])
        name = trial["trace"][:-4]
        interval = release_log.split("DEPART " + name + " people=0", 1)[1].split("TRACE " + name, 1)[0]
        require(interval.count("Successfully filled 2 block(s)") == 1 and "Teleported" not in interval, name)
        for player, x in ((trial["inside"], 25.5), (trial["outside"], 23.5)):
            positions = [line.split("BODY " + player + " ", 1)[1].split() for line in interval.splitlines()
                         if "BODY " + player + " " in line]
            require(len(positions) > 40 and all(float(v[0].split("=")[1]) == x and
                                                float(v[2].split("=")[1]) == .5 for v in positions), name)
        samples = trial["samples"]
        require(min(s["above"][0] for s in samples) == trial["min_y_above_lift"] and
                64.5 < trial["min_y_above_lift"] < 67.5, trial["trace"])
        require(all(s["above"][1] == 20 for s in samples) and samples[-1]["above"][0] == 68.5, trial)
        require(20 - min(s["beside"][1] for s in samples) == trial["control_damage"] > 0, trial["trace"])
    require(pairings == {(s, n) for s in SPEEDS for n in ("LiftTest1", "LiftTest2")}, "Missing a control")
    require([{k: v for k, v in d.items() if k != "samples"} for d in drops["drops"]] == meta["drop"], "Drop table")
    for label in SIDE:
        side = json.loads(z.read(f"side/{label}.json"))
        require(side["passed"] and side["plugin_sha256"] == meta["plugin_sha256"], label)
        for path, saved in zip(side["trips"], meta["side_view"][label], strict=True):
            key = series_id("E", path["from"], path["speed"])
            name = path["side"]["observations"]
            chart = compress_side(name, z.read("side/" + name))
            require(data[label][key] == chart and len(chart["clock"]) >= 100, name)
            require(all(a < b for a, b in zip(chart["clock"], chart["clock"][1:])), name)
            reading = path["side"]
            require(dict(speed=path["speed"], start=path["from"], **reading) == saved, name)
            moving = [r for r in rows(z.read("side/" + name)) if 64.005 < float(r["e_deck"]) < 68.495]
            require(len(moving) == reading["samples"] >= 45, name)
            for metric, a, b in (("first_to_deck", "remote1", "e_deck"), ("second_to_deck", "remote2", "e_deck"),
                                 ("between_feet", "remote1", "remote2")):
                require(gaps(float(r[a])-float(r[b]) for r in moving) == reading[metric], name)
        require(len(data[label]) == len(side["trips"]) == 2 * len(SPEEDS), label)
    for label in ("walk-all", "walk-motion-250ms"):
        obs = json.loads(z.read(f"observer/{label}.json"))
        require(obs["passed"] and obs["plugin_sha256"] == meta["plugin_sha256"], label)
        if label == "walk-all":
            require(obs["lever"] and obs["exterior_buttons"] and obs["isolated"]["power"] == "false", "Controls")
            require(obs["east_walkway"]["y"] == 68.5 and obs["west_walkway"]["y"] == 69, "Bypass paths")
            require(obs["e_late"]["y"] == 68.5 and 24 < obs["e_late"]["x"] < 27, "Late arrival")
            require(obs["e_step_off"]["end"]["x"] < 23.9 and obs["closed_gate"]["z"] == 3.3, "Exit")
            require(obs["a_door"]["tp"] == 1 and obs["a_door"]["end"]["y"] == 69, "A transfer")
            require(obs["b_shift"]["mounted_samples"] >= 60 and obs["c_jump"]["keys"]["jump"] > 0, "B or C")
            require(obs["d_jump"]["impulses"] == 1, "D")
        require(sum(isinstance(r, dict) and "e_shell" in r for r in obs.values()) == len(SPEEDS) * 2, label)
        for record in obs.values():
            if not isinstance(record, dict) or "trace" not in record:
                continue
            require(rows(z.read("observer/" + record["trace"]))[0]["player"] == "LiftObserver", label)
            sample = rows(z.read("observer/" + record["client"]))
            require(len(sample) > 100, label)
            if "change" in record:
                transitions = [(a, b) for a, b in zip(sample, sample[1:]) if float(b["y"]) - float(a["y"]) > 4.9]
                require(len(transitions) == 1, "Expected one A transfer")
                a, b = transitions[0]
                for field in ("x", "z", "yaw", "pitch"):
                    require([float(a[field]), float(b[field])] == record["change"][field], field)
                    require(abs(float(a[field]) - float(b[field])) < .001, field)
            if "e_deck" in record:
                for surface in ("e_shell", "e_deck"):
                    distances = [float(r["y"])-float(r[surface]) for r in sample
                                 if 64.005 < float(r["e_deck"]) < 68.495 and math.isfinite(float(r[surface]))]
                    require(dict(samples=len(distances), **gaps(distances)) == record[surface], record["client"])
    for label in INPUTS:
        check_inputs(z, label, meta["plugin_sha256"], ("IDLE", *SPEEDS), 6, label == "held",
                     meta["input_trials"][label])
    print("6 paired drops, 12 side series, 48 key-input trials and Observer records verified")


def check_inputs(z, folder, build, modes, repeats, held, summary=None, *, completed=True):
    def read(filename):
        return z.read(folder + "/" + filename)

    taps = json.loads(read("trials.json"))
    require(taps["passed"] == completed and taps["plugin_sha256"] == build, "tap build")
    commands = {}
    key = None
    for line in read("input.txt").decode().splitlines():
        tick, event, *args = line.split()
        if event == "record":
            key = args[0] + ".csv"
            commands[key] = []
        elif event == "key":
            commands[key].append((int(tick), args))
    require(len(commands) == len(taps["trials"]) == len(modes)*repeats, "tap input timestamps")
    windows = Counter()
    for speed in modes:
        group = [r for r in taps["trials"] if r["speed"] == speed]
        require(len(group) == repeats, "taps")
        if summary is not None:
            require([r["delta_x"] for r in group] == summary[speed]["dx"], speed)
            require(sum(r["jump_response"] for r in group) == summary[speed]["jumps"], speed)
        for r in group:
            test = rows(read(r["client"]))
            (right, args1), (jump, args2) = commands[r["client"]]
            require(args1 == ["right", "8" if held else "3"] and args2 == ["jump", "4"], r)
            require(int(test[0]["client_tick"]) <= right < jump <= int(test[-1]["client_tick"]), r)
            goal = 64 if speed == "IDLE" else 68.5
            require(r["end"]["hp"] == 20 and abs(r["end"]["y"] - goal) < .00005, r)
            require(test[-1]["ground"] == "true" and abs(float(test[-1]["y"]) - goal) < .00005, r)
            require(all(t["passenger"] == "false" for t in test), r)
            require(abs(float(test[-1]["x"]) - r["end"]["x"]) < .001, r)
            x0 = 24.6 if held else 25.5
            require(abs(float(test[0]["x"])-x0) < .001 and round(r["end"]["x"] - x0, 5) == r["delta_x"], r)
            require(max(float(t["vy"]) for t in test) == r["max_client_vy"], r)
            require((r["max_client_vy"] > .20) == r["jump_response"], r)
            if summary is not None:
                # The command is held for four client ticks. Only label a fully observed interval.
                active = [t for t in test if jump <= int(t["client_tick"]) < jump + 4]
                contact = ("ground" if any(t["ground"] == "true" for t in active) else
                           "air" if len(active) == 4 else "incomplete")
                windows[contact, r["jump_response"]] += 1
            if speed != "IDLE":
                raw = rows(read(r["trace"]))
                require(any(t["right"] == "true" for t in raw) and any(t["jump"] == "true" for t in raw), r)
                require(all(t["teleports"] == t["impulses"] == "0" and t["speed"] == speed for t in raw), r)
    if windows:
        print(f"{folder} four-tick jump windows by (ground contact, jump response): {dict(windows)}")


def precision(z, meta):
    check_inputs(z, "short", meta["plugin_sha256"], ("IDLE", *SPEEDS), 4, False, completed=False)
    last = json.loads(z.read("short/trials.json"))["trials"][-1]
    client = rows(z.read("short/" + last["client"]))[-1]
    server = rows(z.read("short/" + last["trace"]))[-1]
    require(client["y"] == server["y"] == "68.500007" and last["end"]["y"] == 68.50001, last)
    require(client["ground"] == server["ground"] == "true", last)
    print("16 earlier short inputs preserved, including the 0.000007-block arrival offset")


def circuit(z, meta):
    d = json.loads(z.read("route/report.json"))
    require(d["passed"] and d["plugin_sha256"] == meta["plugin_sha256"], "Route build")
    require(d["passenger"]["main"] == "net.minecraft.client.main.Main", "Route passenger")
    sample = rows(z.read("route/circuit.csv"))
    movement = d["movement"]
    require(movement == meta["route"] and len(sample) == movement["samples"] >= 800, "Route samples")
    require(all(r["passenger"] == "false" for r in sample), "Mounted on route")
    steps = []
    for a, b in zip(sample, sample[1:]):
        dt = int(b["client_tick"]) - int(a["client_tick"])
        require(dt > 0, "Route clock")
        steps.append((math.hypot(float(a["x"])-float(b["x"]), float(a["z"])-float(b["z"])) / dt,
                      abs(float(a["y"])-float(b["y"])) / dt, dt))
    dx, dy, gap = map(max, zip(*steps))
    require(round(dx, 6) == movement["max_horizontal"] < .36 and
            round(dy, 6) == movement["max_vertical"] < .6, "Unexpected movement")
    require(gap == movement["longest_step"] and sum(t for _, _, t in steps) == movement["ticks"], "Route timing")
    require(any(-26 < float(r["x"]) < -25 and abs(float(r["y"]) - 67) < .02 and
                .3 < float(r["z"]) < 2.8 for r in sample), "Did not step on the stopped car")
    cursor = 0
    for key, target in d["stops"].items():
        require(target["hp"] == 20, key)
        cursor = next(i for i in range(cursor, len(sample))
                      if all(abs(float(sample[i][k])-target[k]) < .02 for k in ("x", "y", "z")))
    log = z.read("console/route.log").decode()
    require("Teleported LiftObserver" not in log and log.count("Teleported LiftTest1") == 1, "Route placement")
    tokens = ("VALVE E false", "CALL E to=1 NO_POWER", "VALVE E true", "CALL E to=1 ACCEPTED",
              "PHASE E OPEN floor=1", "CALL E to=0 ACCEPTED", "PHASE E OPEN floor=0")
    for token in tokens:
        require(token in log, token)
        log = log.split(token, 1)[-1]
    commands = z.read("route/input.txt").decode().splitlines()
    require(sum(s.endswith(" use") for s in commands) == 4, "Expected four physical controls")
    for key, names, end in (("up", {"LiftTest1"}, 68.5), ("down", {"LiftTest1", "LiftObserver"}, 64)):
        file = d[key]["file"]
        trip = rows(z.read("route/" + file))
        require({r["player"] for r in trip} == names, file)
        for name in names:
            data = [r for r in trip if r["player"] == name]
            require(len(data) == (146 if end == 68.5 else 148) and float(data[-1]["y"]) == end, file)
            require(all(r["speed"] == "SLOW" and r["teleports"] == r["impulses"] == "0" and
                        r["mounted"] == "false" for r in data), file)
            plinth(data, file)
    print("Continuous walk through old shaft, valve service and joint return checked")


def recovery(z, meta):
    d = json.loads(z.read("recovery/report.json"))
    require(d["passed"] and d["plugin_sha256"] == meta["plugin_sha256"], "Recovery build")
    require({k: d[k] for k in meta["recovery"]} == meta["recovery"], "Recovery summary")
    log = z.read("console/recovery.log").decode()
    require(log.count("Emergency stop E") == 1 and "IllegalStateException: Ram removed" in log, "Emergency")
    require(log.count(" aborted") == 4, "Expected four interruptions")

    def occupants(text, expected_z, expected):
        require(f"tagged={meta['scenery']} scenery={meta['scenery']}" in text, "Unexpected residual entities")
        for name in ("LiftTest1", "LiftTest2"):
            record = text.split("BODY " + name + " ", 1)[1].splitlines()[0]
            body = dict(pair.split("=") for pair in record.split())
            require(float(body["hp"]) == 20 and float(body["y"]) == 64 and
                    float(body["z"]) >= expected_z and body["riding"] == body["modified"] == "false" and
                    float(body["gravity"]) == .08, (expected, name, body))

    after_reset = log.split("TRACE " + d["reset"][-1] + " aborted", 1)[1].split("SPEED E PULSE", 1)[0]
    occupants(after_reset, 6, "Reset")
    before, after = log.split("Emergency stop E", 1)
    require("Killed Shulker" in before.split("DEPART " + d["emergency"], 1)[1], "Missing support removal")
    emergency = after.split("CALL E to=1 NO_POWER", 1)[0]
    require("LAB E phase=OPEN floor=0 power=false" in emergency and "breaker=false valve=true" in emergency,
            "Breaker was not isolated")
    occupants(emergency, 6, "Emergency")
    shutdown = after.split("DEPART " + d["interrupted"], 1)[1]
    for event in ("VALVE E false", "phase=RUN floor=0 power=false gates=true,true",
                  "Stopping the server", "TRACE " + d["interrupted"] + " aborted"):
        require(event in shutdown, ("Shutdown", event))
        shutdown = shutdown.split(event, 1)[1]
    for trace in (*d["reset"], d["emergency"], d["interrupted"]):
        require(log.count("TRACE " + trace + " aborted") == 1, trace)
        rr = rows(z.read(f"recovery/{trace}.csv"))
        require(all(float(r["health"]) == 20 for r in rr), trace)
        if trace.startswith("B"):
            require(any(r["mounted"] == "true" for r in rr), trace)
        if trace.startswith("D"):
            require(any(float(r["gravity"]) < 0 for r in rr), trace)
        if trace == d["interrupted"]:
            require(65 <= int(rr[-1]["backing"]) < 68 and int(rr[-1]["tick"]) < 192, trace)
    log = z.read("console/recovery-restart.log").decode()
    require(d["base_cells"] == 9 and all(f"plinth-clear-{i}" in log for i in range(9)), "Incomplete plinth")
    require("LAB E phase=OPEN floor=0 power=false" in log and "breaker=true valve=false" in log, "Restart")
    occupants(log.split("plinth-clear-8", 1)[1].split("VALVE E true", 1)[0], 10, "Rejoin")
    file = d["next_trip"]["file"]
    samples = rows(z.read("recovery/" + file))
    for name in ("LiftTest1", "LiftTest2"):
        rr = [r for r in samples if r["player"] == name]
        require(len(rr) == 205 and float(rr[-1]["y"]) == 68.5 and float(rr[-1]["health"]) == 20, file)
        plinth(rr, file)
    print("Seat and gravity release, removed support, interrupted ascent, restart and next trip checked")


def freight(z, meta):
    d = json.loads(z.read("freight/report.json"))
    require(d["passed"] and d["client2_delay_ms"] == 250, "Freight test not complete")
    for k in ("plugin_sha256", "client_sha1", "pack_sha1"):
        require(d[k] == meta[k], f"Freight build {k}")
    expected = dict(legs=13, clients=d["clients"], recipient=d["recipient"],
                    item_samples=len(d["samples"]), client2_delay_ms=250)
    require(expected == meta["freight"], "Freight manifest")
    console = z.read("console/freight.log").decode()
    before, mid = console.split("Summoned new Barrel")
    motion, delivery = mid.split("Modified entity data of Barrel")
    require(before.count("Teleported Lift") == 4 and "Teleported" not in motion, "Unexpected placement")
    require(motion.count("DEPART E-") == motion.count(" complete") == 13, "Missing leg")
    coords = dict(zip(("LiftTest" + str(k) for k in FREIGHT_SLOTS),
                      ((24.6, -.4), (26.4, -.4), (24.6, 1.4), (26.4, 1.4))))
    require(d["recipient"] in coords, "Unknown recipient")
    marker = "Barrel has the following entity data: "
    evidence = [line.split(marker)[1] for line in motion.splitlines() if marker in line]
    require(len(evidence) == 4 * len(d["samples"]), "Missing shipment observation")
    age = -1
    for i, point in enumerate(d["samples"]):
        uid, when, position, stack = evidence[4*i:4*i+4]
        require(uid == d["entity"] and int(when[:-1]) == point["age"] > age, ("Item continuity", i))
        require([float(v[:-1]) for v in position[1:-1].split(", ")] == [25.5, point["y"], .5], (i, position))
        require(d["tag"] in stack and 'id: "minecraft:barrel"' in stack and "count: 3" in stack, stack)
        age = point["age"]
    require([r["leg"] for r in d["samples"]] == sorted(r["leg"] for r in d["samples"]), "Freight chronology")
    require(d["samples"][0]["y"] == 64 and d["samples"][0]["leg"] == 0, "Loading location")
    schedule = [s for s in SPEEDS * 2 for _ in range(2)] + ["SLOW"]
    for i, (trip, speed) in enumerate(zip(d["trips"], schedule, strict=True)):
        file, goal = trip["file"], (64 if i % 2 else 68.5)
        require(trip["bay"] == "E" and trip["from"] == i % 2 and trip["speed"] == speed, file)
        departure = "DEPART " + file[:-4] + " people=4 speed=" + speed
        after = motion.split(departure, 1)[1]
        motion = after.split("TRACE " + file[:-4] + " complete", 1)[1]
        require(f"PHASE E OPEN floor={1-i%2}" in motion.split("DEPART", 1)[0], file)
        points = [s for s in d["samples"] if s["leg"] == i + 1]
        require(len(points) >= 10 and any(65 < r["y"] < 68 for r in points) and
                points[-1]["phase"] == "OPEN" and points[-1]["y"] == goal, file)
        require(after.split("DEPART", 1)[0].count(marker) == len(points) * 4, "Item observation window")
        trace = rows(z.read("freight/" + file))
        require({r["player"] for r in trace} == set(coords), file)
        for name, pos in coords.items():
            path = [r for r in trace if r["player"] == name]
            count = {"NORMAL": (85, 121), "SLOW": (146, 148), "PULSE": (205, 148)}[speed][i % 2]
            require([int(r["tick"]) for r in path] == list(range(count)), (name, file))
            require(all((float(r["x"]), float(r["z"])) == pos and float(r["health"]) == 20 and
                        r["mounted"] == "false" and float(r["gravity"]) == .08 and r["speed"] == speed and
                        r["impulses"] == r["teleports"] == "0" for r in path), (name, file))
            require(float(path[-1]["y"]) == float(path[-1]["cargo"]) == trip["riders"][name]["landed"]
                    == goal, (name, file))
            plinth(path, file)
    receipt = [s for s in delivery.splitlines() if d["tag"] in s]
    require(len(receipt) == 1 and d["recipient"] + " has the following entity data:" in receipt[0] and
            'id: "minecraft:barrel"' in receipt[0] and "count: 3" in receipt[0], receipt)
    print(f"Four stock riders on 13 consecutive legs, {len(d['samples'])} shipment observations and pickup checked")


def pilots(z, _meta=None):
    index = json.loads(z.read("index.json"))
    meta = index["initial"]
    first = ("IDLE", "NORMAL", "SLOW")
    step = index["interval_test"]["plugin_sha256"]
    profiles = tuple(index["interval_test"]["interval"])
    check_inputs(z, "taps", meta["plugin_sha256"], first, 6, False)
    check_inputs(z, "walk-taps", step, profiles, 6, False)
    check_inputs(z, "held-taps", step, first + profiles, 4, True)
    for key in ("short_step_failure", "edge_step_failure"):
        if key in meta:
            result = meta[key]
            trial = rows(z.read("taps/" + result["client"]))
            require(abs(float(trial[-1]["x"]) - result["end"]["x"]) < .001, key)
            require(float(trial[-1]["y"]) == 68.5 and result["end"]["hp"] == 20, key)
            if key == "short_step_failure":
                require(float(trial[-1]["x"]) - float(trial[0]["x"]) < .2, key)
            else:
                require(23.7 < float(trial[-1]["x"]) < 24, key)
                require("people=0" in z.read("taps/edge-step.log").decode(), key)
    print("60 earlier trials and two boundary cases checked separately")


def support(z, meta):
    """Keep the original timeout and its targeted retest separate from the comparison matrix."""
    ref = json.loads(z.read("index.json"))
    require(ref["server_setting"] == "allow-flight=false" and ref["delay_ms"] == 250, ref)
    for folder in ("before", "after"):
        report = json.loads(z.read(folder + "/report.json"))
        original = folder == "before"
        require(report["passed"] != original and report["client2_delay_ms"] == 250, folder)
        require(len(report["trips"]) == (12 if original else 6), folder)
        require((report["plugin_sha256"] != meta["plugin_sha256"]) == original, folder)
        for key in ("paper_sha256", "client_sha1", "protocol", "pack_sha1", "libraries_verified"):
            require(report[key] == meta[key], key)
        log = z.read(folder + "/console.log").decode()
        require(("LiftTest2 was kicked for floating too long!" in log) == original, folder)
        for i, port in enumerate((25672, 25674), 1):
            receipt = z.read(f"{folder}/LiftTest{i}.txt").decode()
            require(f"Connecting to 127.0.0.1, {port}" in receipt and "vanilla, server/" in receipt, folder)
        if original:
            file = ref["failure"]
            require("DEPART " + file[:-4] + " people=2 speed=PULSE" in log, file)
            trips = rows(z.read("before/" + file))
            counts = Counter(r["player"] for r in trips)
            require(counts == {"LiftTest1": 205, "LiftTest2": 126}, counts)
            require("backing" not in trips[0] and trips[-1]["player"] == "LiftTest1", file)
            require(float(trips[-1]["y"]) == 68.5, file)
            continue
        for index, t in enumerate(report["trips"]):
            require(t["bay"] == "E" and t["from"] == index % 2 and t["speed"] == "PULSE", t)
            file = t["file"]
            sample = rows(z.read("after/" + file))
            end = 64 if index % 2 else 68.5
            for name in ("LiftTest1", "LiftTest2"):
                rr = [r for r in sample if r["player"] == name]
                require([int(r["tick"]) for r in rr] == list(range(148 if index % 2 else 205)), file)
                require(all(r["speed"] == "PULSE" and r["teleports"] == r["impulses"] == "0" and
                            r["mounted"] == "false" and float(r["gravity"]) == .08 and
                            float(r["health"]) == 20 for r in rr), file)
                require(float(rr[-1]["y"]) == float(rr[-1]["cargo"]) == t["riders"][name]["landed"] == end, file)
                plinth(rr, file)
    print("Original disconnection and six two-player plinth retests verified separately")


def verify_overhead(report, log, restart, receipt):
    """Reconstruct the positions before and after the interruption from Paper's console output."""
    def fields(line):
        return dict(pair.split("=", 1) for pair in line.split())

    start = log.split("F_DEPART " + report["interrupted"], 1)[1]
    before, after = start.split("F emergency stop")
    require("F_CROSS tick=126 y=67.0" in before and "F_clear_30" in before and
            "Teleported Shulker" in before, "F fault setup")
    require("Missing, turned or uneven support at 66/6" in after and
            after.count("F_physical_high") == after.count("F_clear_36") == after.count("F_clear_30") == 2,
            "F physical checks")
    require("F_DOCK " not in log and "F_REQUEST " not in after and "F_DEPART " not in after and
            after.count("停机检修") == 2, "F fault lock")
    for interrupted, section_log, key, count in ((False, before, "before", 3), (True, after, "after", 4)):
        groups = section_log.split("GANTRY phase=")[1:]
        require(len(groups) == len(report[key]) == count, key)
        for g, sample in zip(groups, report[key], strict=True):
            s = fields("phase=" + g.splitlines()[0])
            require(s == sample["state"] and s["fault"] == str(interrupted).lower(), s)
            require(s["cross"] == "true" and s["landing"] == "-1" and s["phase"] == "MOVE", s)
            require((s["shells"] == "0" and float(s["deck"]) == 68.5) if interrupted else
                    (s["shells"] == "9" and 67 <= float(s["deck"]) < 68), s)
            for name in ("LiftTest1", "LiftTest2", "LiftTest4"):
                r = fields(g.split("BODY " + name + " ", 1)[1].splitlines()[0])
                require(r == sample["people"][name] and float(r["hp"]) == 20 and r["riding"] == "false"
                        and r["modified"] == "false" and float(r["gravity"]) == .08, r)
                x, y, z = (float(r[k]) for k in "xyz")
                if name == "LiftTest4":
                    require((x, y, z) == (55.5, 64., 6.5), r)
                elif interrupted:
                    require(53 < x < 58 and y == 64 and 9.5 < z < 14, r)
                else:
                    require(54 < x < 57 and 67 <= y < 68 and 5 < z < 8, r)
    require(float(report["before"][-1]["state"]["deck"]) > float(report["before"][0]["state"]["deck"]),
            "F not moving")
    require(len({sample["state"]["t"] for sample in report["after"]}) == 1, "F advanced after the stop")
    restored = fields("phase=" + restart.split("GANTRY phase=", 1)[1].splitlines()[0])
    require(restored == report["restored"] and restored["phase"] == "OPEN" and restored["fault"] == "false"
            and restored["floor"] == restored["landing"] == "0" and restored["cross"] == "false"
            and float(restored["deck"]) == 64 and restored["shells"] == "0", "F not restored")
    require(report["rejoined"] == report["clients"][2] and "Connecting to 127.0.0.1, 25672" in receipt and
            "Reloading ResourceManager: " + report["rejoined"]["resources"] in receipt and
            "JOIN LiftTest4 protocol=776 brand=vanilla" in restart and restart.count("F_physical_low") == 2
            and "F emergency stop" not in restart, "F rejoin")


def check_gantry(meta):
    info = meta["gantry"]
    pilot = OUT / "gantry-pilot.zip"
    archive = OUT / "gantry.zip"
    digest(pilot, info["pilot_sha256"])
    digest(archive, info["traces_sha256"])
    with ZipFile(pilot) as z:
        require(z.testzip() is None and b"68.45290" in z.read("seams.txt"), "F pilot")
        require(b"x=56.06050" in z.read("swap/position.log") and
                not json.loads(z.read("swap/report.json"))["passed"], "F staging trial")
        for label in ("first-stop", "longer-stop"):
            require(not json.loads(z.read(label + "/report.json"))["passed"], "Original F failure was edited")
            failure, = (f for f in z.namelist() if f.startswith(label + "/F-1-"))
            require(any(r["phase"] == "OPEN" and r["y"] == "64.000246" for r in rows(z.read(failure))), failure)
    with ZipFile(archive) as z:
        require(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())), archive)
        js = (OUT / "crossing.js").read_text(encoding="utf8").strip()
        cutaway = json.loads(js.removeprefix("const crossingData = ").removesuffix(";"))
        require(len(cutaway) == 2, "F section data")
        for label, count in (("gantry", 12), ("traverse", 2), ("overhead", 2)):
            path = label + "/"
            report = json.loads(z.read(path + "report.json"))
            log = z.read(path + "events.log").decode()
            require(report["passed"] and len(report["trips"]) == count, label)
            require(report["gantry_sha256"] == info["gantry_sha256"] and report["client2_delay_ms"] == 250, label)
            for key in ("plugin_sha256", "client_sha1", "pack_sha1"):
                require(report[key] == meta[key], key)
            people = ["LiftTest1", "LiftTest2"] + ([] if label == "traverse" else ["LiftTest4"])
            require([c["name"] for c in report["clients"]] == people, label)
            for c in report["clients"]:
                name = c["name"]
                receipt = z.read(path + name + ".txt").decode()
                port = "25674" if name == "LiftTest2" else "25672"
                require(c["main"] == "net.minecraft.client.main.Main" and
                        "Connecting to 127.0.0.1, " + port in receipt, name)
                require("Reloading ResourceManager: " + c["resources"] in receipt, name)
                require(("vanilla, server/" in receipt) == (name != "LiftTest2"), name)
                require(f"JOIN {name} protocol=776 brand=vanilla" in log, name)
            if label == "overhead":
                restart = z.read(path + "restart.log").decode()
                verify_overhead(report, log, restart, z.read(path + "restart-LiftTest4.txt").decode())
                log = restart
            for i, trip in enumerate(report["trips"] + report.get("controls", [])):
                file = trip["file"]
                require(file.startswith("F-" + str(i % 2) + "-"), file)
                raw = z.read(path + file)
                if label == "traverse" and i < 2:
                    require(cutaway[i] == section(raw, file), (file, "F section data"))
                riders = people[:2] if i < count else ["LiftObserver"] if i < count + 2 else []
                if label == "overhead":
                    riders = ["LiftTest4"]
                require(trip == audit(raw, file, riders), file)
                before, after = log.split("F_DEPART " + file[:-4])
                require("F_LOCK" in before.split("F_REQUEST")[-1], file)
                journey = after.split("F_DOCK " + file[:-4], 1)
                require(len(journey) == 2 and "Teleported " not in journey[0], file)
                require(("F_CROSS tick=126 y=67.0" in journey[0]) == (i % 2 == 0), file)
                if label == "gantry":
                    x = trip["riders"]["LiftTest1"]["x"]
                    require(x == ((55., 56.) if i < 8 else (54.5, 56.5))[(i // 2) % 2], file)
                    if not i % 2:
                        require("F_clear_30" in journey[0] and "F_clear_36" in journey[1].split("F_REQUEST")[0], file)
            if label == "overhead":
                continue
            for case, observations in report["holds"].items():
                require(len(observations) == 4, case)
                for reading in observations:
                    s = reading["state"]
                    require(s["phase"] == "WAIT" and s["landing"] == "1" and s["cross"] == "true"
                            and s["shells"] == "0" and float(s["deck"]) == 68.5, case)
                    require(s["blocked"] == ("DOOR" if case == "door" else "PASSAGE"), case)
                    p = reading["pedestrian"]
                    if case in ("item", "late"):
                        require(p is None, case)
                    else:
                        require(float(p["hp"]) == 20 and float(p["y"]) == (68.5 if case == "door" else 64), case)
                        if case == "edge":
                            require(float(p["x"]) == 52.8, case)
            if label == "gantry":
                require(set(report["holds"]) == {"edge", "centre", "door", "item", "late"}, label)
                require(log.count("F_LOCK") == count + 1 and log.count("Summoned new Brick") == 2, label)
                late = log.split("F_REQUEST to=0")[-2].split("F_DEPART")[0]
                require(late.index("F_LOCK") < late.index("F_OBSTACLE PASSAGE") <
                        late.index("F_OBSTACLE NONE") < late.rindex("F_LOCK"), "Did not reopen")
            else:
                require(list(report["holds"]) == ["pedestrian"] and len(report["controls"]) == 4, label)
                require(report["gate"]["x"] == 52.7 and report["ladder"]["y"] == 68.5, label)
                require(z.read(path + "input.txt").decode().count(" use") == 4, "F button trials")
                samples = rows(z.read(path + "pedestrian.csv"))
                require(len(samples) == report["movement"]["samples"] and
                        all(float(r["y"]) == 64 and r["passenger"] == "false" for r in samples), "Walkway")
                require(float(samples[0]["x"]) < 52 and max(float(r["x"]) for r in samples) > 59.4
                        and float(samples[-1]["x"]) < 52, "Did not cross in both directions")
                up = rows(z.read(path + report["trips"][0]["file"]))
                under = [r for r in up if r["player"] == "LiftObserver" and 54 < float(r["x"]) < 57]
                require(len(under) == report["under"]["samples"] >= 10, "Passage samples")
                require(all(float(r["y"]) == 64 and r["cross"] == r["forward"] == "true" for r in under), label)
                a, b = [float(r["deck"]) for r in (under[0], under[-1])]
                require([a, b] == report["under"]["heights"] and 67 <= a < b < 68.5, "Not moving overhead")
    print("Gantry F: 12 stock journeys, five holds, moving overhead crossing, ladder and four buttons")
    print("Gantry F fault with occupied passage, evacuation, restart and stock round trip")


def artwork(pack):
    # Check the whole vanilla item -> selector -> custom model -> PNG chain.
    materials = dict(polished_tuff="deck", iron_block="shutter", polished_andesite="ruler",
                     black_concrete="bellows", yellow_concrete="stripe", red_concrete="wheel")
    with ZipFile(pack) as assets:
        entries = [i for i in assets.infolist() if not i.is_dir()]
        require(assets.testzip() is None and len(entries) == 1 + len(materials)*3, "Pack contents")
        fmt = json.loads(assets.read("pack.mcmeta"))["pack"]
        require(fmt["min_format"] == fmt["max_format"] == [88, 0], "Pack format")
        for material, model in materials.items():
            select = json.loads(assets.read(f"assets/minecraft/items/{material}.json"))["model"]
            require(select["type"] == "minecraft:select" and select["property"] == "minecraft:custom_model_data"
                    and select["index"] == 0, material)
            require(select["fallback"]["model"] == "minecraft:block/" + material, material)
            case, = select["cases"]
            require(case["when"] == "lift:" + model and case["model"]["model"] == "lift:item/" + model, model)
            geometry = json.loads(assets.read(f"assets/lift/models/item/{model}.json"))
            require("parent" in geometry or geometry.get("elements"), model)
            for texture in geometry["textures"].values():
                if texture.startswith("#"):
                    require(texture[1:] in geometry["textures"], texture)
                    continue
                require(texture.startswith("lift:item/"), texture)
                png = assets.read(f"assets/lift/textures/{texture[5:]}.png")
                require(png.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", png[16:24]) == (96, 96), texture)
        for entry in entries:
            require(assets.read(entry) == (ROOT / "pack" / entry.filename).read_bytes(), entry.filename)
    print("Pack format 88.0, six model selectors, fallbacks and textures verified")


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--build", action="store_true", help="Also compare the local plugin and resource pack")
    build = arg.parse_args().build
    meta = json.loads((OUT / "run.json").read_bytes())
    digest(OUT / "traces.zip", meta["traces_sha256"])
    for label, fn in (("pilots", pilots), ("support", support), ("precision", precision)):
        file = OUT / (label + ".zip")
        digest(file, meta[label + "_sha256"])
        with ZipFile(file) as z:
            require(z.testzip() is None and len(set(z.namelist())) == len(z.namelist()), f"Bad {label} archive")
            fn(z, meta)
    text = (OUT / "series.js").read_text(encoding="utf8").strip()
    data = json.loads(text.removeprefix("const records = ").removesuffix(";"))
    with ZipFile(OUT / "traces.zip") as z:
        require(z.testzip() is None and len(set(z.namelist())) == len(z.namelist()), "Bad archive")
        clients(z, meta)
        measured(z, meta, data)
        auxiliary(z, meta, data)
        circuit(z, meta)
        recovery(z, meta)
        freight(z, meta)
    check_gantry(meta)
    check_multi(build)
    if build:
        digest(ROOT / "build/libs/GantryLab.jar", meta["gantry"]["gantry_sha256"])
        jar = ROOT / "build/libs/LiftLab.jar"
        pack = ROOT / "build/distributions/lift-lab-26.2.zip"
        digest(jar, meta["plugin_sha256"])
        digest(pack, meta["pack_sha1"])
        artwork(pack)
        with ZipFile(jar) as z:
            require(z.read(pack.name) == pack.read_bytes(), "Embedded pack differs")
        print("Matching LiftLab.jar and ZIP")


if __name__ == "__main__":
    main()
