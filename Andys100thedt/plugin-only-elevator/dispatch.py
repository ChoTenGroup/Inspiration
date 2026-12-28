"""M: two stock clients and one delivery. Call one tick either side of the west gallery cutoff."""
from __future__ import annotations

import argparse
import re
import time

from multistop import RIDERS, arrived, heights, landing, last_west_tick, request, run, scheduled_west
from rig import check, log
from verify import body, join

ITEM = "Barrel has the following entity data: "


def sample(p, report, entity):
    """Read an unmounted item's identity, contents, age and position. Never edit it during the journey."""
    n = p.send(*(f"data get entity {entity} {field}" for field in ("UUID", "Item", "Age", "Pos")),
               "multilift status")
    end = p.wait("MULTI phase=", n, 4)
    state = dict(v.split("=", 1) for v in p.lines[end].split("MULTI ", 1)[1].split())
    check(state["fault"] == "false", state)
    replies = [s.split(ITEM, 1)[1] for s in p.lines[n:end] if ITEM in s]
    check(len(replies) == 4, (replies, state))
    uid, item, age, pos = replies
    check(re.fullmatch(r"\[I; -?\d+, -?\d+, -?\d+, -?\d+\]", uid), uid)
    check(uid == report.setdefault("shipment", uid), "A different item was substituted")
    check('id: "minecraft:barrel"' in item and 'count: 3' in item and report["tag"] in item, item)
    x, y, z = (float(v.removesuffix("d")) for v in pos[1:-1].split(", "))
    check(x == 71.5 and z == 6.5 and 63.999 < y < 68.501, pos)
    age = int(age.removesuffix("s"))
    history = report["samples"]
    check(not history or age > history[-1]["age"], age)
    fixed = state["phase"] in ("WAIT", "OPEN")
    if fixed:
        check(y == heights(p.middle)[int(state["floor"])], (y, state))
    history.append(dict(leg=len(report["trips"]) + (1 if len(history) else 0), age=age, y=y,
                        t=int(state["t"]), phase=state["phase"], deck=float(state["deck"])))
    return state


def west(p, report, desired, reply):
    # Poll the public status command. Do not pause Paper or alter tick rate. The response log is authoritative.
    response = scheduled_west(p, desired)
    report["calls"].append(response)
    check(f"to=1 {reply} phase=MOVE t={desired} " in response, (desired, response))
    log(f"West called at t={desired} / {reply}")


def travel(p, report, entity, offset, target, when=None, reply=None):
    begin = p.wait("MULTI_DEPART M-", offset, 14)
    limit = time.monotonic() + 45
    first = len(report["samples"])
    while time.monotonic() < limit:
        state = sample(p, report, entity)
        if state["phase"] in ("WAIT", "OPEN"):
            break
        if when is not None and when - int(state["t"]) <= 15:
            west(p, report, when, reply)
            when = None
        time.sleep(.28)
    else:
        raise TimeoutError("No delivery")
    check(when is None and len(report["samples"]) >= first+10, state)
    return arrived(p, report, begin, target, waiting=reply is not None)


def delivery(p, report):
    for slot in (1, 2):
        report["clients"].append(join(p, slot, slot == 1, lagged=slot == 2, size=(640, 360)))
    landing(p, 0)
    p.send("tp LiftTest1 71.5 64 6.5 180 0", "tp LiftTest2 72.5 64 7.5 180 0")
    time.sleep(1.2)
    actors = p.status()
    for name, pos in zip(RIDERS, ((71.5, 6.5), (72.5, 7.5)), strict=True):
        body(actors[name], 64)
        check(tuple(float(actors[name][k]) for k in "xz") == pos, actors[name])
    tag = report["tag"] = f"west_{time.time_ns()}"
    report.update(samples=[], calls=[])
    entity = f"@e[type=minecraft:item,tag={tag},limit=1]"
    props = 'm_freight:"' + tag + '"'
    contents = 'id:"minecraft:barrel",count:3,components:{"minecraft:custom_data":{' + props + '}}'
    nbt = ('{Item:{' + contents + '},Tags:["' + tag + '"],PickupDelay:32767s,Motion:[0.0d,0.0d,0.0d]}')
    cutoff = last_west_tick(p.middle, p.pulse)
    try:
        n = p.send(f"summon minecraft:item 71.5 64.01 6.5 {nbt}")
        p.wait("Summoned new Barrel", n, 3)
        time.sleep(.6)
        sample(p, report, entity)
        # 0 -> 1 -> 2 -> 1 -> 0 (last possible stop), 0 -> 2 -> 1 -> 2 -> 0 -> 1 (one tick later).
        for late in (False, True):
            for target, tick in ((2, cutoff), (0, 81)):
                if late and target == 0:
                    travel(p, report, entity, request(p, 2), 2)
                first, second = (target, 1) if late else (1, target)
                offset = travel(p, report, entity, request(p, target), first, tick + late,
                                "QUEUED" if late else "INSERTED")
                travel(p, report, entity, offset, second)

        check(not any("Teleported " in s or "MULTI_TELEPORT" in s for s in p.lines[n:]), "Unexpected staging")
        n = p.send(f"data merge entity {entity} {{PickupDelay:0s}}")
        p.wait("Modified entity data of Barrel", n, 3)
        time.sleep(.9)
        n = p.send(*(f"execute if data entity {name} Inventory[{{{contents}}}] run say M_VERIFY_delivery_{name}"
                     for name in RIDERS),
                   f"execute unless entity {entity} run say M_VERIFY_collected")
        end = p.wait("M_VERIFY_collected", n, 4)
        recipient, = [name for name in RIDERS if any("M_VERIFY_delivery_" + name in s for s in p.lines[n:end])]
        report["recipient"] = recipient
        landing(p, 1)
        log(f"Three barrels received by {recipient} at Y{p.middle}.")
    finally:
        if p.process.poll() is None:
            match = "minecraft:barrel[minecraft:custom_data~{" + props + "}]"
            p.send(f"execute if entity {entity} run minecraft:kill {entity}",
                   *(f"execute if items entity {name} container.* {match} run minecraft:clear {name} {match} 3"
                     for name in RIDERS))
            p.status()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--middle", type=float, choices=(66, 66.5), default=66.5)
    parser.add_argument("--pulse", action="store_true")
    args = parser.parse_args()
    name = "delivery-half" if args.middle == 66.5 else "delivery-integer"
    run(name + ("-pulse" if args.pulse else ""), args.middle, delivery, offline=args.offline,
        skip_build=args.skip_build, pulse=args.pulse)
