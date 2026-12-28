"""Visit every M control on foot, using only the observer's input after the initial placement."""
from __future__ import annotations

import argparse

from multistop import arrived, landing, run
from observer import DIR, args_for_observer, attached
from pickup import conclude, mark
from rig import check
from route import Camera, walk_to
from walk import NAME, move, press, save_inputs, snap, stage


def circuit(p, r):
    camera = Camera(p, False)
    stage(p, "71.5 64 12.40 180 -6")
    press("hud off")
    suffix = "half" if p.middle == 66.5 else "integer"
    before = len(p.lines)
    r["batch"] = "buttons_" + suffix
    press(f"record {r['batch']} 5800")
    mark(p, r, "entry", 64)
    snap("m_front_" + suffix)
    walk_to(camera, 71.5, 6.5)
    camera.turn(180, 0)
    move("forward", 13)
    rear = mark(p, r, "back", 64)
    check(abs(rear["z"] - 5.30) < .001, rear)
    walk_to(camera, 71.5, 6.5)
    landing(p, 0)
    car = 0

    def push(x, y, z, target, inside):
        n = camera.operate((x, y, z), f"MULTI_REQUEST to={target} ACCEPTED")
        expected = f"car={car}" if inside else f"hall={target}"
        p.wait(f"MULTI_BUTTON {expected} x={int(x)} to={target}", n, 2)
        p.wait("MULTI_DEPART", n, 5)
        if inside and car == 0 and target == 2:
            camera.turn(180, -6)
            snap("m_travel_" + suffix, 2.35)
        arrived(p, r, n, target, (NAME,) if inside else ())

    for dest in (1, 2, 1, 0, 2, 0):
        camera.turn(180, -6)
        if car != 1 or dest == 2:
            snap(f"m_panel_{car}_{suffix}")
        push(70.5 if dest == (1 if car == 0 else 0) else 72.5, (65.5, 68.5, 70.5)[car], 4.12, dest, True)
        if dest == 1:
            walk_to(camera, 66.5, 6.5)
            mark(p, r, f"exit_{car}", 66.5)
            camera.turn(-90, 1)
            snap("m_reenter_" + suffix)
            walk_to(camera, 71.5, 6.5)
            mark(p, r, f"reenter_{car}", p.middle)
        car = dest

    # Reach all three external calls without relocating the observer or using a console call.
    walk_to(camera, 71.5, 13.65)
    walk_to(camera, 66.5, 13.65)
    walk_to(camera, 66.5, 6.5)
    mark(p, r, "west", 66.5)
    push(68.5, 68.5, 4.12, 1, False)
    walk_to(camera, 66.5, 13.55)
    walk_to(camera, 73.5, 13.55)
    walk_to(camera, 73.5, 11.25)
    mark(p, r, "ground", 64)
    push(73.5, 65.5, 9.12, 0, False)
    walk_to(camera, 73.5, 13.45)
    walk_to(camera, 77.5, 13.45)
    camera.turn(180, -11)
    snap("m_ladder_" + suffix)
    move("forward", 62)
    mark(p, r, "ladder", 68.5)
    walk_to(camera, 73.5, 10.85)
    mark(p, r, "top", 68.5)
    push(73.5, 70.5, 9.12, 2, False)
    camera.turn(153, -6)
    snap("m_bridge_" + suffix)
    conclude(p, r, DIR / (r["batch"] + ".csv"), before)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--middle", type=float, choices=(66., 66.5), default=66.5)
    options = parser.parse_args()
    args = args_for_observer(width=960, height=540)

    def visit(p, report):
        with attached(p, args):
            circuit(p, report)
        save_inputs(p.label)

    run("buttons-half" if options.middle == 66.5 else "buttons-integer", options.middle,
        visit, offline=options.offline, skip_build=options.skip_build)


if __name__ == "__main__":
    main()
