"""Paper + two verified, unmodified vanilla 26.2 clients. No Observer classes on the classpath."""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
import math
import time

import lab
import vanilla
from delay import delayed
from rig import CENTER, Paper, RESULTS, SPEEDS, check, feet, log, samples, saved_stations

PLAYERS = ("LiftTest1", "LiftTest2")


def body(row, dest=None):
    check(float(row["hp"]) == 20 and row["riding"] == "false", row)
    check(row["modified"] == "false" and abs(float(row["gravity"]) - .08) < 1e-6, row)
    if dest is not None:
        check(abs(float(row["y"]) - dest) < .005, f"Missed landing at {dest}: {row}")


def landing(status, bay, floor, players):
    row = status[bay]
    check(row["phase"] == "OPEN" and int(row["floor"]) == floor, row)
    check(row["gates"] == ("true,false" if floor else "false,true"), row)
    check(status["RUNTIME"]["tagged"] == status["RUNTIME"]["scenery"], f"Entity leak: {status['RUNTIME']}")
    for name in players:
        check(name in status, f"{name} disconnected before arrival at {bay}{floor}")
        body(status[name], feet(bay, floor))


def loaded(name, pack):
    folder = lab.LOCAL / name
    lines = (folder / "logs/latest.log").read_text(encoding="utf8", errors="replace").splitlines()
    reloads = [line.split("Reloading ResourceManager: ")[1] for line in lines if "Reloading ResourceManager: " in line]
    expected = "vanilla" + (", server/00000000/" + lab.PACK_ID if pack else "")
    check(reloads and reloads[-1] == expected, f"Unexpected resource manager for {name}: {reloads}")
    check(not any("lift:" in line and any(word in line for word in ("WARN", "ERROR")) for line in lines),
          f"{name}: see model or texture errors in latest.log")
    if pack:
        sha = lab.digest(lab.PACK, "sha1")
        lab.verify(folder / "downloads" / lab.PACK_ID / sha, sha)
    return expected


def receipt(label, name, text):
    # Keep just the local endpoint, renderer and resource-manager lines. No account/profile data.
    fields = ("Reloading ResourceManager: ", "Connecting to 127.0.0.1,", "Backend library: ")
    lines = [line for line in text.splitlines() if any(token in line for token in fields)]
    check(len(lines) >= 3, f"Incomplete {name} client startup")
    (RESULTS / f"{label}-{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf8")


def join(p, slot, pack, lagged=False, size=(960, 540)):
    name = f"LiftTest{slot}"
    n = len(p.lines)
    child = vanilla.launch(slot, pack, *size, lagged=lagged)
    p.clients[name] = child
    p.wait(f"JOIN {name} protocol=776 brand=vanilla", n, 100)
    time.sleep(1.2)
    cmd = child.args
    main = cmd[cmd.index("-cp") + 2]
    check(main == "net.minecraft.client.main.Main" and "observer-classes" not in " ".join(cmd), "Non-stock client")
    check(child.poll() is None, "Client closed before verification")
    resource = loaded(name, pack)
    receipt(p.label, name, (lab.LOCAL / name / "logs/latest.log").read_text(encoding="utf8", errors="replace"))
    log(f"Joined {name}, {resource}")
    return {"name": name, "main": main, "resources": resource}


def analyze(path: Path, status, names, speed="NORMAL"):
    with path.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    check({r["player"] for r in rows} == set(names), f"Passenger census mismatch: {path}")
    bay, start, _ = path.stem.split("-")
    dest = feet(bay, 1 - int(start))
    check(all(r["speed"] == speed for r in rows), f"Unexpected speed on {path}")
    result = {"file": path.name, "bay": bay, "from": int(start), "speed": speed, "riders": {}}
    for name in names:
        rr = [r for r in rows if r["player"] == name]
        check([int(r["tick"]) for r in rr] == list(range(samples(bay, start, speed))), f"Incomplete trip {path}")
        check(all(r["health"] == "20.00" for r in rr), f"Damage on trip {path}")
        dy = [abs(float(r["y"]) - float(r["deck"])) for r in rr]
        drift = [math.hypot(float(r["x"]) - float(rr[0]["x"]), float(r["z"]) - float(rr[0]["z"])) for r in rr]
        check(max(drift) < .025, f"Idle rider drifted {max(drift)} on {path}")
        last = rr[-1]
        tp, push = int(last["teleports"]), int(last["impulses"])
        mounted = sum(r["mounted"] == "true" for r in rr)
        check(mounted >= 70 if bay == "B" else mounted == 0, f"Passenger state {mounted} on {path}")
        if bay in "ABE":
            check((tp, push) == ((0, 0) if bay == "E" else (1, 0)), f"Unexpected movement on {path}")
        if bay == "C":
            check(0 <= push <= (9 if start == "0" else 0), f"Unexpected pulses on {path}")
        if bay == "D":
            check(push == 1 and tp <= 1, f"Unexpected drift correction on {path}")
        if bay == "E":
            top = [float(r["ram"]) for r in rr]
            blocks = [int(r["backing"]) for r in rr]
            cargo = [float(r["cargo"]) for r in rr]
            check(all(math.isfinite(v) for v in cargo + top), f"Missing physical witness {path}")
            check(max(abs(a - b) for a, b in zip(top, top[1:])) <= .16, f"Support gap {path}")
            check(abs(cargo[-1] - dest) < .005 and abs(top[-1] - dest) < .005, f"Cargo missed {path}")
            check(set(blocks) == set(range(64, 69)), f"Incomplete plinth {path}: {sorted(set(blocks))}")
            check(all(b <= y + 1e-6 for b, y in zip(blocks, top)), f"Plinth above platform {path}")
            for i in range(1, len(rr)):
                if blocks[i] > blocks[i - 1]:
                    check(blocks[i] <= float(rr[i]["y"]) and blocks[i] <= cargo[i], f"Occupied plinth {rr[i]}")
            result["cargo_end"] = cargo[-1]
            result["max_cargo_ram_gap"] = round(max(abs(a - b) for a, b in zip(cargo, top)), 6)
        result["riders"][name] = {
            "samples": len(rr), "transfers": tp, "impulses": push, "mounted_ticks": mounted,
            "max_gap": round(max(dy), 6), "p95_gap": round(sorted(dy)[math.ceil(len(dy)*.95)-1], 6),
            "max_horizontal": round(max(drift), 6), "max_ping": max(int(r["ping"]) for r in rr),
            "health": float(status[name]["hp"]), "landed": float(status[name]["y"])}
    return result


def trip(p, bay, start, names, speed="NORMAL"):
    p.stage(bay, start, names)
    n = p.send(f"lift call {bay} {1-start}")
    p.wait(f"DEPART {bay}-{start}-", n)
    if speed != "NORMAL":
        p.send("lift speed E normal")
    row = p.status()[bay]
    check(row["gates"] == "true,true" and row["phase"] == "RUN", row)
    if bay == "E":
        check(row["speed"] == speed, "Changed speed while running")
    path, _ = p.arrived(bay, 1 - start, n)
    status = p.status()
    landing(status, bay, 1 - start, names)
    result = analyze(path, status, names, speed)
    log(f"{path.name} {speed} " + " ".join(f"{v['landed']:5.2f}m/{v['transfers']}tp/{v['impulses']}v "
                                   f"gap={v['max_gap']:.3f}" for v in result["riders"].values()))
    return result


def faults(p, report):
    """Use the same controller as wall buttons. Console teleports are limited to test fixtures."""
    ok = report["checks"]
    p.reset()
    p.stage("B", 0, PLAYERS[:1])
    p.stage("E", 0, PLAYERS[1:])
    n = p.send(*(f"lift call {bay} 1" for bay in CENTER))
    p.wait("DEPART E-0-", n)
    time.sleep(.45)
    parallel = p.status()
    for bay in CENTER:
        check(parallel[bay]["phase"] == "RUN" and parallel[bay]["gates"] == "true,true", parallel[bay])
    check(parallel[PLAYERS[0]]["riding"] == "true" and parallel[PLAYERS[1]]["riding"] == "false", parallel)
    paths = {bay: p.arrived(bay, 1, n)[0] for bay in CENTER}
    status = p.status()
    for bay in CENTER:
        names = PLAYERS[:1] if bay == "B" else PLAYERS[1:] if bay == "E" else []
        landing(status, bay, 1, names)
        if names:
            analyze(paths[bay], status, names)
    ok.append("five_parallel_shafts")
    log("Simultaneous five-shaft departure passed.")
    p.reset()
    p.send("tp LiftTest1 25.5 64 2.5", "tp LiftTest2 25.5 64 6")
    time.sleep(.6)
    n = p.send("lift call E 1")
    time.sleep(1.6)
    row = p.status()["E"]
    check(row["blocked"] == row["pending"] == "true" and row["phase"] == "OPEN", row)
    p.send("tp LiftTest1 25.5 64 5")
    p.wait("PHASE E CLOSING", n)
    p.send("tp LiftTest1 25.5 64 2.5")
    p.wait("OBSTRUCTION E", n)
    p.wait("PHASE E OPEN floor=0", n)
    landing(p.status(), "E", 0, [])
    check(not any("DEPART E" in line for line in p.lines[n:]), "Lift left with blocked threshold")
    ok += ["hold_obstructed", "reopen_on_crossing"]
    p.send("tp LiftTest1 25.5 64 5")
    time.sleep(.35)
    n = p.send("lift call E 1")
    p.wait("PHASE E CLOSING", n)
    p.send("lift power E off", "lift call E 1")
    p.wait("CALL E to=1 NO_POWER", n)
    p.wait("PHASE E OPEN floor=0", n)
    status = p.status()
    landing(status, "E", 0, [])
    check(status["E"]["power"] == "false", status["E"])
    ok.append("pre_departure_cut")
    p.send("lift power E on")
    p.stage("E", 0, PLAYERS)
    n = p.send("lift call E 1", "lift call E 1")
    p.wait("CALL E to=1 ALREADY", n)
    p.wait("DEPART E-0-", n)
    p.send("lift call E 0", "lift power E off")
    p.wait("CALL E to=0 QUEUED", n)
    path, _ = p.arrived("E", 1, n)
    status = p.status()
    landing(status, "E", 1, PLAYERS)
    check(status["E"]["power"] == status["E"]["pending"] == "false", status["E"])
    analyze(path, status, PLAYERS)
    ok += ["coalesced_call", "power_loss_lands_and_cancels_queue"]
    p.send("lift power E on")
    n = p.send("lift call E 0")
    p.wait("DEPART E-1-", n)
    p.send("lift call E 1", "lift call E 1")
    p.wait("CALL E to=1 QUEUED", n)
    p.wait("CALL E to=1 ALREADY", n)
    down, idx = p.arrived("E", 0, n)
    status = p.status()
    landing(status, "E", 0, PLAYERS)
    analyze(down, status, PLAYERS)
    time.sleep(1.25)
    check(p.status()["E"]["phase"] == "OPEN", "Return without dwell")
    up, _ = p.arrived("E", 1, idx)
    status = p.status()
    landing(status, "E", 1, PLAYERS)
    analyze(up, status, PLAYERS)
    ok.append("one_return_after_dwell")
    log("Obstruction, pre/post power loss, reverse queue passed.")

    p.stage("D", 0, PLAYERS)
    n = p.send("lift call D 1")
    p.wait("DEPART D-0-", n)
    time.sleep(.7)
    check(p.status()[PLAYERS[1]]["modified"] == "true", "Gravity test never active")
    p.send("tp LiftTest2 0.5 64 11.5")
    time.sleep(.3)
    body(p.status()[PLAYERS[1]], 64)
    p.arrived("D", 1, n)
    landing(p.status(), "D", 1, PLAYERS[:1])
    ok.append("detach_restores_attributes")

    p.stage("B", 0, PLAYERS)
    n = p.send("lift call B 1")
    p.wait("DEPART B-0-", n)
    time.sleep(.8)
    check(p.status()[PLAYERS[1]]["riding"] == "true", "Not seated")
    p.send("kick LiftTest2 end-of-ride-test")
    p.wait("LiftTest2 left the game", n)
    p.arrived("B", 1, n)
    landing(p.status(), "B", 1, PLAYERS[:1])
    ok.append("mid_trip_quit")
    p.send("lift valve close", "lift power E off", "lift power E on")
    isolated = p.status()["E"]
    check(isolated["valve"] == isolated["power"] == "false" and isolated["breaker"] == "true", isolated)
    ok.append("breaker_respects_closed_supply")
    log("External departure and disconnection passed.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cycles", type=int, default=1)
    ap.add_argument("--bays", default="ABCDE")
    ap.add_argument("--speed", choices=[s.lower() for s in SPEEDS], help="Run just one profile with --bays E")
    ap.add_argument("--offline", action="store_true", help="Use cached Gradle dependencies")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--mixed", action="store_true", help="Second stock client declines the pack")
    ap.add_argument("--extended", action="store_true", help="Interlocks, faults, disconnect and restart")
    ap.add_argument("--rtt", type=int, default=0, help="Additional round-trip delay for client 2 in ms")
    opts = ap.parse_args()
    if opts.cycles < 1 or not opts.bays or not set(opts.bays) <= set(CENTER):
        ap.error("Use at least one cycle and bays such as ABCDE.")
    if opts.speed and opts.bays != "E":
        ap.error("--speed requires --bays E.")
    lab.prepare()
    if not opts.skip_build:
        lab.build(opts.offline)
    lab.deploy()
    paths = vanilla.classpath()
    label = "mixed" if opts.mixed else "stock"
    if opts.bays != "ABCDE":
        label += "-" + opts.bays + ("-" + opts.speed if opts.speed else "")
    if opts.rtt:
        label += f"-{opts.rtt}ms"
    report = {
        "time_utc": datetime.now(timezone.utc).isoformat(), "paper_sha256": lab.PAPER,
        "mc": "26.2", "protocol": 776, "client_sha1": vanilla.CLIENT, "libraries_verified": len(paths) - 1,
        "asset_index_sha1": lab.digest(vanilla.GAME / "assets/indexes/32.json", "sha1"),
        "plugin_sha256": lab.digest(lab.PLUGIN), "pack_sha1": lab.digest(lab.PACK, "sha1"),
        "client2_delay_ms": opts.rtt, "clients": [], "trips": [], "checks": [], "passed": False}
    RESULTS.mkdir(exist_ok=True, parents=True)

    def save():
        (RESULTS / f"{label}.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")

    save()
    with saved_stations():
        with delayed(opts.rtt), Paper(label) as p:
            p.reset()
            report["clients"].append(join(p, 1, True))
            report["clients"].append(join(p, 2, not opts.mixed, bool(opts.rtt)))
            report["scenery"] = p.status()["RUNTIME"]["scenery"]
            save()
            for _ in range(opts.cycles):
                for bay in opts.bays:
                    speeds = (opts.speed.upper(),) if opts.speed else SPEEDS
                    for speed in (speeds if bay == "E" else ("NORMAL",)):
                        if bay == "E":
                            p.speed(speed)
                        for start in (0, 1):
                            report["trips"].append(trip(p, bay, start, PLAYERS, speed))
                            save()
            if opts.extended:
                faults(p, report)
                save()
        if opts.extended:
            with Paper(label + "-restart") as restarted:
                status = restarted.status()
                landing(status, "E", 1, [])
                check(status["E"]["power"] == "false" and status["B"]["floor"] == "1", status)
                check(status["E"]["valve"] == "false" and status["E"]["breaker"] == "true", status)
                restarted.send("lift power E off", "lift valve open")
                check(restarted.status()["E"]["power"] == "false", "Valve bypassed breaker")
                restarted.send("lift power E on")
                check(restarted.status()["E"]["power"] == "true", "Power did not return")
                report["checks"].append("valve_respects_open_breaker")
                check(status["RUNTIME"]["scenery"] == report["scenery"], status)
                report["checks"].append("restart_preserves_landing_and_power")
    report["passed"] = True
    save()
    log(f"PASS {len(report['trips'])} measured trips and {len(report['checks'])} additional checks.")


if __name__ == "__main__":
    main()
