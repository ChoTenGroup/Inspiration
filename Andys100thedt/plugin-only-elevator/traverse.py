"""Cross underneath F on foot while two stock clients rise, then test the doors, calls and ladder."""
from __future__ import annotations

import argparse
import csv
import json
import math
import time

from crossing import F_TRACES, RIDERS, compare_air, docked, hold, run, status
from observer import DIR, args_for_observer, attached, send
from rig import RESULTS, check, log
from route import Camera, walk_to
from tools.gantry_checks import parse
from verify import join
from walk import NAME, move, pose, press, save_inputs, snap, stage, wait_file

CHAPTERS = {
    "west": ("西廊   /   F 号悬吊台", "台上有两名原版乘客。横穿通道被铜格栅封住。"),
    "run": ("卷扬机启动", "每升高一格，下一排碰撞箱就接过两人的重量。"),
    "cross": ("台面已升高 3 格", "侧门打开。趁它还在上升，从台下走到对面。"),
    "east": ("东廊", "回头看。两名乘客已经到了检修桥。"),
    "return": ("再往回走", "这次停在台面正下方，向地坪发出下行请求。"),
    "wait": ("有人在下方", "上面的人仍在等候。只要通道里有人，平台就不能下行。"),
    "clear": ("让出通道", "走出西门。通道清空后，两侧格栅会一起关上。"),
    "down": ("下行", "刚才的请求继续执行。两名乘客靠重力跟着台面下降。"),
    "home": ("回到地坪", "两名乘客满血到站。横穿通道仍然关闭。"),
}


def underpass(p, report, film):
    camera = Camera(p, film)
    camera.yaw, camera.pitch = -90, -19
    stage(p, "49.8 64 6.5 -90 -19")
    press("hud off")
    move("forward", 21)
    report["gate"] = pose(p)
    check(abs(report["gate"]["x"] - 52.7) < .001, report["gate"])
    move("back", 13)
    for i, x, z in ((1, 55., 6.), (2, 56., 7.)):
        p.send(f"tp LiftTest{i} {x} 64 {z} 90 0")
    time.sleep(.8)
    start = len(p.lines)
    batch = report["batch"] = "passage_" + str(int(time.time()))
    path = DIR / (batch + ".csv")
    press(f"record {batch} 2400")
    if film:
        press(f"burst {batch} 2100")
        camera.chapter("west")
        time.sleep(1.7)
    snap("gantry_closed")
    n = p.send("gantry call 1")
    p.wait("F_DEPART", n, 4)
    camera.chapter("run")
    p.wait("F_CROSS tick=126 y=67.0", n, 10)
    camera.chapter("cross")
    compare_air(p)
    # First crossing is one unbroken forward press. The camera looks up as the deck passes overhead.
    send("key forward 48")
    if film:
        time.sleep(.56)
        camera.turn(-90, -52)
        time.sleep(.4)
        camera.turn(-90, -6)
    else:
        time.sleep(2.4)
    time.sleep(.58)
    report["east"] = pose(p)
    check(report["east"]["x"] > 59.4 and report["east"]["y"] == 64, report["east"])
    report["trips"].append(docked(p, n, 1))
    camera.chapter("east")
    camera.turn(90, -19)
    snap("gantry_open")
    if film:
        time.sleep(1.75)
    data = parse((F_TRACES / report["trips"][0]["file"]).read_bytes())
    under = [r for r in data if r["player"] == NAME and 54 < float(r["x"]) < 57]
    check(len(under) >= 10 and all(r["cross"] == "true" and r["forward"] == "true" and
                                  float(r["y"]) == 64 and r["hp"] == "20.00" for r in under), under)
    heights = [float(r["deck"]) for r in under]
    check(67 <= min(heights) < max(heights) < 68.5, heights)
    report["under"] = dict(ticks=[int(under[0]["tick"]), int(under[-1]["tick"])],
                           heights=[min(heights), max(heights)], samples=len(under))
    log(f"Passed under a moving platform: {report['under']}")
    camera.chapter("return")
    walk_to(camera, 55.5, 6.5)
    camera.turn(90, -66)
    snap("gantry_below")
    n = p.send("gantry call 0")
    camera.chapter("wait")
    report["holds"]["pedestrian"] = hold(p, n, "PASSAGE", NAME)
    if film:
        time.sleep(1.25)
    camera.chapter("clear")
    walk_to(camera, 50.15, 6.5)
    p.wait("F_LOCK", n, 4)
    camera.turn(-90, -19)
    camera.chapter("down")
    p.wait("F_DEPART", n)
    report["trips"].append(docked(p, n, 0))
    check(not any("Teleported " in line for line in p.lines[start:]), "Unexpected positioning in passage trial")
    if film:
        camera.chapter("home")
        time.sleep(2)
        press("cut", .45)
    press("finish")
    with wait_file(path).open() as source:
        rows = list(csv.DictReader(source))
    check(all(float(r["y"]) == 64 and r["passenger"] == "false" for r in rows), "Walkway not level")
    steps = [abs(float(b["x"]) - float(a["x"])) / (int(b["client_tick"]) - int(a["client_tick"]))
             for a, b in zip(rows, rows[1:])]
    check(max(steps) < .26 and max(float(r["x"]) for r in rows) > 59.4, "Walkway discontinuity")
    report["movement"] = dict(samples=len(rows), max_step=max(steps), end=pose(p))
    check(status(p)["cross"] == "false", "Passage not secured at ground level")


def controls(p, report):
    camera = Camera(p, False)
    operations = report["controls"] = []
    # The crossing trial has finished. Clear the deck for the button operator at the lower stop.
    p.send(*(f"tp {name} {x} 64 11.5 180 0" for name, x in zip(RIDERS, (1.5, -1.5), strict=True)))
    walk_to(camera, 50.15, 11.5)
    walk_to(camera, 55.5, 11.5)
    camera.turn(180, -5)
    snap("gantry_front")
    for to in (1, 0):
        walk_to(camera, 55.5, 6.5)
        n = camera.operate((55.5, 65.5 if to else 70.5, 4.12), f"F_REQUEST to={to}")
        operations.append(docked(p, n, to, (NAME,)))
        walk_to(camera, 55.5, 11.50)
        where = pose(p)
        check(abs(where["y"] - (68.5 if to else 64)) < .00005 and where["hp"] == 20, where)
    walk_to(camera, 55.5, 13.42)
    walk_to(camera, 60.5, 13.42)
    camera.turn(180, -8)
    move("forward", 62)
    report["ladder"] = loc = pose(p)
    check(math.isclose(loc["y"], 68.5) and loc["hp"] == 20, loc)
    walk_to(camera, 57.5, 10.85)
    n = camera.operate((57.5, 70.5, 9.12), "F_REQUEST to=1")
    operations.append(docked(p, n, 1, ()))
    # Isolate the other exterior control. The ladder and both interior buttons were reached on foot.
    stage(p, "57.5 64 11.5 180 3")
    n = camera.operate((57.5, 65.5, 9.12), "F_REQUEST to=0")
    operations.append(docked(p, n, 0, ()))
    log("Four right-clicks and east ladder verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--film", action="store_true")
    options = parser.parse_args()
    if options.film:
        from tour_movie import encode, prepare
        prepare()
    args = args_for_observer(width=960, height=540)

    def visit(p, report):
        for slot in (1, 2):
            report["clients"].append(join(p, slot, slot == 1, lagged=slot == 2, size=(480, 270)))
        with attached(p, args):
            underpass(p, report, options.film)
            controls(p, report)
        save_inputs(p.label)

    result = run("traverse", visit, offline=options.offline, skip_build=options.skip_build)
    if options.film:
        encode(result, label="traverse", stops=CHAPTERS, minimum=600, pedestrian=True)
        (RESULTS / "traverse.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
