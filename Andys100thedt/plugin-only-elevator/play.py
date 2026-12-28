"""Open the lab and a private, unmodified vanilla 26.2 window. Closing the game stops this Paper instance."""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
import time

import lab
import vanilla
from rig import Paper, RESULTS, SPEEDS, check, log, saved_stations
from verify import analyze, landing, loaded, receipt

VISITOR = "LiftVisitor"


def note(server, message):
    payload = json.dumps({"text": message, "color": "aqua"}, ensure_ascii=False)
    server.send(f"tellraw {VISITOR} " + payload)


def gallery_call(server, when, game, strict):
    if when == "early":
        time.sleep(1.6)
        if game.poll() is None:
            server.send("multilift call 1")
        return
    from multistop import last_west_tick, scheduled_west
    late = when == "late"
    target = last_west_tick(server.middle, server.pulse) + int(late)
    try:
        result = scheduled_west(server, target)
    except (RuntimeError, TimeoutError):
        if strict:
            raise
        log("Manual control. The requested demonstration was interrupted.")
        return
    actual = int(result.split(" t=")[1].split()[0])
    reply = result.split()[1]
    if strict:
        check(actual == target and reply == ("QUEUED" if late else "INSERTED"), result)
    detail = {"INSERTED": "先停西廊，再上桥。", "QUEUED": "先到桥面，再回西廊。"}.get(reply, "按当前队列运行。")
    note(server, f"西廊呼叫实收第 {actual} 刻   /   {detail}")
    log(f"West gallery, requested t={target}, received {result}")


def visit(server, ride, route=False, crossing=False, multi=False, *, strict=False, west="early"):
    if route:
        # Set the initial room using the lab controls. No script drives the visitor or the route.
        server.reset()
        server.speed("SLOW")
        n = server.send("lift valve close")
        server.wait("VALVE E false", n, 3)
    if ride:
        server.reset("E")
        server.speed(ride.upper())
    start = len(server.lines)
    game = vanilla.launch(3, width=1280, height=720)
    server.clients[VISITOR] = game
    server.wait(f"JOIN {VISITOR} protocol=776 brand=vanilla", start, 100)
    time.sleep(1.5)
    log("Loaded " + loaded(VISITOR, True))
    if multi:
        server.send(f"tp {VISITOR} 71.5 64 6.5 63 7",
                    'tellraw LiftVisitor {"text":"M 号三站梯   /   选了 2 层。途中西廊会呼梯，请看西侧层门。","color":"gold"}')
        if west == "early":
            note(server, "在 1 层可以走出西廊，留在台上则继续上桥。试试 /multilift ride 0。")
        else:
            note(server, "请留在台上看停站顺序。行程结束后可用 /multilift ride 0 回地坪。")
        time.sleep(3)
        if game.poll() is None and VISITOR in server.status():
            i = server.send("multilift call 2")
            try:
                server.wait("MULTI_DEPART M-02-", i, 12)
            except TimeoutError:
                if strict:
                    raise
                log("Manual control. Use /multilift to return to the ground-floor entrance.")
            else:
                gallery_call(server, west, game, strict)
    if crossing:
        server.send(f"tp {VISITOR} 49.8 64 6.5 -90 -19",
                    'tellraw LiftVisitor {"text":"F 号悬吊台即将上行。看见绿色的通行标志后，向前走进台下。","color":"gold"}',
                    'tellraw LiftVisitor {"text":"站在正下方试试 /gantry call 0。走出另一端后回头看。用 /gantry 回正门。","color":"aqua"}')
        time.sleep(2.5)
        if game.poll() is None and VISITOR in server.status():
            server.send("gantry call 1")
    if route:
        server.send('tellraw LiftVisitor {"text":"检修单 03   /   E 台有电，供油阀关闭。","color":"gold"}',
                    'tellraw LiftVisitor {"text":"从左手边的旧井上桥，去桥东端的阀室恢复供油。叫来 E 台，乘它回到地坪。","color":"aqua"}')
    if ride:
        # One initial placement. The visitor can turn, move and leave at will.
        server.send(f"tp {VISITOR} 25.5 64 0.5 56 16")
        time.sleep(3)
        if game.poll() is None and VISITOR in server.status():
            server.send("lift call E 1")
    return game


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use cached Gradle dependencies")
    parser.add_argument("--skip-build", action="store_true")
    start = parser.add_mutually_exclusive_group()
    start.add_argument("--ride", choices=[s.lower() for s in SPEEDS],
                       help="Start on E and dispatch it once. Preserve pre-visit station settings on exit.")
    start.add_argument("--route", action="store_true", help="Start at the lobby with E isolated for the walking tour")
    start.add_argument("--crossing", action="store_true", help="Start on the west side of F and send it upstairs")
    start.add_argument("--multi", action="store_true", help="Ride M, stop at the west gallery, then finish upstairs")
    parser.add_argument("--multi-pulse", action="store_true", help="Use with --multi for a pulsed ascent")
    parser.add_argument("--west", choices=("early", "last", "late"), default="early",
                        help="With --multi: call early, at the cutoff or one tick later")
    parser.add_argument("--middle", type=float, choices=(66., 66.5), default=66.5, help="West gallery landing Y")
    parser.add_argument("--check", action="store_true", help="Verify the initial route or one hands-off trip, then exit")
    args = parser.parse_args()
    if not args.multi and (args.multi_pulse or args.west != "early" or args.middle != 66.5):
        parser.error("--multi-pulse, --west and --middle require --multi")
    if args.check and not (args.ride or args.route or args.crossing or args.multi):
        parser.error("--check requires --ride, --route, --crossing or --multi")
    lab.prepare()
    if not args.skip_build:
        lab.build(args.offline)
    lab.deploy()
    log("Leave the controls untouched until arrival." if args.check else
        "Close the Minecraft window when finished. Use /lift for the map and controls.")
    restore = saved_stations() if args.ride or args.route or args.crossing or args.multi else nullcontext()
    label = "three-stops" if args.multi else "west" if args.crossing else "inspect" if args.route else "visit"
    if args.multi_pulse:
        label += "-pulse"
    if args.middle == 66:
        label += "-integer"
    if args.west != "early":
        label += "-" + args.west
    with restore, Paper(label, gantry=args.crossing, multi=args.multi, middle=args.middle, pulse=args.multi_pulse) as server:
        offset = len(server.lines)
        game = visit(server, args.ride, args.route, args.crossing, args.multi, strict=args.check, west=args.west)
        if args.check:
            cmd = game.args
            main_class = cmd[cmd.index("-cp") + 2]
            check(main_class == "net.minecraft.client.main.Main" and "observer-classes" not in " ".join(cmd),
                  "Vanilla main class")
            if args.multi:
                from multistop import arrived
                trips = {"trips": []}
                late = args.west == "late"
                reply = "QUEUED" if late else "INSERTED"
                first, second = (2, 1) if late else (1, 2)
                j = server.wait("MULTI_REQUEST to=1 " + reply, offset, 5)
                response = server.lines[j].split("MULTI_REQUEST ", 1)[1]
                j = arrived(server, trips, j, first, (VISITOR,), waiting=True)
                arrived(server, trips, j, second, (VISITOR,))
                chat = (lab.LOCAL / VISITOR / "logs/latest.log").read_text(encoding="utf8", errors="replace")
                check("[CHAT] M 号三站梯" in chat and "/multilift ride 0" in chat, "Missing west gallery prompt")
                if args.west != "early":
                    check("[CHAT] 西廊呼叫实收第 " in chat, "Missing server receipt")
                receipt(label, VISITOR, chat)
                trips.update(main=main_class, client_sha1=vanilla.CLIENT, multi_sha256=lab.digest(lab.MULTI),
                             resource_pack=lab.digest(lab.PACK, "sha1"), response=response, west=args.west,
                             middle=args.middle, pulse=args.multi_pulse)
                (RESULTS / f"{label}.json").write_text(json.dumps(trips, indent=2) + "\n", encoding="utf8")
                log(f"PASS stock visitor 0 -> {first} -> {second}.")
                return
            if args.crossing:
                from crossing import compare_air, docked
                server.wait("F_CROSS tick=126 y=67.0", offset, 15)
                compare_air(server)
                docked(server, offset, 1, riders=())
                actor = server.status()[VISITOR]
                check(float(actor["x"]) == 49.8 and float(actor["y"]) == 64 and float(actor["hp"]) == 20, actor)
                chat = (lab.LOCAL / VISITOR / "logs/latest.log").read_text(encoding="utf8", errors="replace")
                check("[CHAT] F 号悬吊台即将上行" in chat and "/gantry call 0" in chat, "Directions not received")
                log("PASS stock visitor on west side, F parked upstairs, passage clear.")
                return
            if args.route:
                status = server.status()
                landing(status, "E", 0, [VISITOR])
                station = status["E"]
                check(station["breaker"] == "true" and station["speed"] == "SLOW", station)
                check(station["power"] == station["valve"] == "false", station)
                check(float(status[VISITOR]["z"]) == 11.5 and float(status[VISITOR]["x"]) == .5, status[VISITOR])
                server.send("lift call E 1")
                server.wait("CALL E to=1 NO_POWER", offset, 3)
                logfile = lab.LOCAL / VISITOR / "logs/latest.log"
                for _ in range(40):
                    lines = logfile.read_text(encoding="utf8", errors="replace")
                    if all("[CHAT] " + text in lines for text in ("检修单 03", "从左手边的旧井上桥")):
                        break
                    time.sleep(.1)
                else:
                    raise RuntimeError("The vanilla visitor did not receive the maintenance note.")
                log("PASS stock visitor in lobby, no power at E, maintenance note received.")
                return
            path, _ = server.arrived("E", 1, offset)
            status = server.status()
            landing(status, "E", 1, [VISITOR])
            result = analyze(path, status, [VISITOR], args.ride.upper())
            log(f"PASS first-person arrival: {result['riders'][VISITOR]}")
            return
        while game.poll() is None:
            if server.process.poll() is not None:
                raise RuntimeError(f"Lab stopped. See build/verification/{label}.log")
            time.sleep(.5)
        if game.returncode:
            raise RuntimeError("Vanilla exited unexpectedly. See .local/LiftVisitor/console.log")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("Visit finished.")
