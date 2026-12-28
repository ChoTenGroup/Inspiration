"""Walk from the floor to M's moving call, hold the middle door and join two stock riders."""
from __future__ import annotations

import argparse
import csv
import json
import time

from multistop import RIDERS, arrived, landing, request, run, status
from observer import DIR, args_for_observer, attached
from rig import RESULTS, check, log
from route import Camera, continuity, walk_to
from verify import join
from walk import NAME, pose, press, save_inputs, snap, stage, wait_file

CHAPTERS = {
    "stairs": ("三站卷扬台   /   M", "从地坪出发，沿西面的半砖楼梯去中层。"),
    "west": ("1   /   西廊", "两名原版乘客在下面的台面上。他们选了顶层的检修桥。"),
    "call": ("途中呼梯", "台面已经离开地坪。趁它还在下方，按下西廊的呼梯钮。"),
    "accepted": ("增加一站", "卷扬台将在西廊停靠，然后继续去检修桥。"),
    "middle": ("到达西廊", "侧门开了。走进门框，在这里多停几秒。"),
    "held": ("有人挡门", "停站时间已过，门仍然开着。刚才的目的地还在。"),
    "board": ("三人同行", "走上台面，让出门口。门锁复查通过后，卷扬台继续上行。"),
    "top": ("2   /   检修桥", "从正面的层门走出去，回头看两名乘客。"),
    "inside": ("返回台内", "按左边的「0 地坪」。这次没人呼梯，直接下到底。"),
    "direct": ("越过西廊", "侧门保持关闭。台面靠收回支撑下降，乘客靠重力跟随。"),
    "home": ("0   /   地坪", "走回楼梯旁的起点。两名乘客和检修员均满血抵达。"),
}


def mark(p, report, label, y):
    point = pose(p)
    check(abs(point["y"] - y) < .00005 and point["hp"] == 20, point)
    report.setdefault("stops", {})[label] = point
    log(f"{label}: {point}")
    return point


def conclude(p, report, path, before):
    press("finish")
    with wait_file(path).open() as source:
        data = list(csv.DictReader(source))
    report["movement"] = continuity(data)
    check(not any("Teleported " in s or "MULTI_TELEPORT" in s for s in p.lines[before:]),
          "Unexpected positioning after start")
    check(all(r["passenger"] == "false" for r in data), "Unexpected ride")


def pickup(p, report, film):
    camera = Camera(p, film)
    camera.yaw, camera.pitch = 145, -5
    stage(p, "70.5 64 13.5 145 -5")
    press("hud off")
    for name, z in zip(RIDERS, (5.6, 7.4), strict=True):
        p.send(f"tp {name} 72.4 64 {z} 90 0")
        time.sleep(.86)
    start = len(p.lines)
    batch = report["batch"] = f"pickup_{int(time.time())}"
    path = DIR / (batch + ".csv")
    press(f"record {batch} 4000")
    if film:
        press(f"burst {batch} 3000")
    camera.chapter("stairs")
    mark(p, report, "steps", 64)
    snap("m_steps")
    if film:
        time.sleep(1.35)
    walk_to(camera, 66.5, 13.55)
    walk_to(camera, 66.5, 6.55)
    camera.turn(-90, 1)
    mark(p, report, "gallery", 66.5)
    camera.chapter("west")
    snap("m_gallery")
    walk_to(camera, 67.4, 6.5)
    n = request(p, 2)
    p.wait("MULTI_DEPART", n, 5)
    camera.chapter("call")
    camera.operate((68.5, 68.5, 4.12), "MULTI_REQUEST to=1 INSERTED")
    camera.chapter("accepted")
    camera.turn(-90, 5)
    pos = arrived(p, report, n, 1, waiting=True)
    camera.chapter("middle")
    snap("m_pickup")
    walk_to(camera, 69.45, 6.5)
    p.wait("MULTI_OBSTACLE MID", pos, 3)
    mark(p, report, "door", 66.5)
    camera.turn(-57, 13)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 9:
        s = status(p)
        check(s["phase"] == "WAIT" and s["blocked"] == "MID" and s["destination"] == "2", s)
        if int(s["remaining"]) == 24:
            break
        time.sleep(.57)
    camera.chapter("held")
    time.sleep(2.0)
    report["door_hold"] = s = status(p)
    check(s["remaining"] == "24" and s["landing"] == "1" and s["blocked"] == "MID", s)
    check(not any("MULTI_LOCK " in line for line in p.lines[pos:]), "Premature departure")
    camera.chapter("board")
    walk_to(camera, 70.88, 6.5)
    camera.turn(-13, -2)
    arrived(p, report, pos, 2, (*RIDERS, NAME))
    camera.chapter("top")
    walk_to(camera, 70.9, 11.19)
    mark(p, report, "bridge", 68.5)
    camera.aim(71.5, 70.25, 6)
    snap("m_top")
    if film:
        time.sleep(1.4)
    camera.chapter("inside")
    walk_to(camera, 70.9, 6.5)
    n = camera.operate((70.5, 70.5, 4.12), "MULTI_REQUEST to=0 ACCEPTED")
    p.wait("MULTI_DEPART", n, 4)
    camera.chapter("direct")
    camera.turn(90, 7)
    if film:
        time.sleep(4.3)
        camera.turn(-27, 6)
    arrived(p, report, n, 0, (*RIDERS, NAME))
    camera.chapter("home")
    walk_to(camera, 70.5, 13.5)
    mark(p, report, "return", 64)
    camera.turn(165, -15)
    snap("m_home")
    if film:
        time.sleep(2.1)
        press("cut", .45)
    conclude(p, report, path, start)
    landing(p, 0)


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
            pickup(p, report, options.film)
        save_inputs(p.label)

    result = run("pickup", 66.5, visit, offline=options.offline, skip_build=options.skip_build)
    if options.film:
        encode(result, label="pickup", stops=CHAPTERS, minimum=700)
        (RESULTS / "pickup.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
