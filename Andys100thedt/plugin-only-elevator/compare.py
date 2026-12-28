"""Record seven first-person ascents, with a foot height read from the Observer client."""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from PIL import Image, ImageDraw, ImageFont

import lab
from observer import DIR, args_for_observer, attached
from rig import CENTER, Paper, RESULTS, check, log, samples, saved_stations
from verify import analyze, landing
from walk import NAME, press, save_inputs, stage, wait_file


# Looking at the shutter in A hides the change of rooms. Look across the open sides of E.
SHOTS = [
    ("A", "NORMAL", "5 1", "封闭货梯", "门关好后，整组乘客一次转移到高 5 格的另一间轿厢。"),
    ("B", "NORMAL", "31 6", "导轨吊笼", "每人坐在一个隐形座位上。吊笼缓起缓停，到站松开。"),
    ("C", "NORMAL", "31 6", "步进平台", "每 8 刻升半格。先弹起乘客，再铺设下一层踏板。"),
    ("D", "NORMAL", "31 6", "悬浮平台", "起步给一次速度，临时调整重力。中途脚下没有实体踏板。"),
    ("E", "NORMAL", "52 10", "液压台  /  常速", "碰撞箱从下方推人和铁锭，先升 3 格，再升 1.5 格。"),
    ("E", "SLOW", "-151 6", "液压台  /  慢速", "看标尺和墙上的砖缝。每刻上升最多约 0.047 格。"),
    ("E", "PULSE", "67 15", "液压台  /  间歇", "44 次顶升，每推一次停 3 刻。停顿给了乘客重新落地的机会。"),
]
FRAMES = DIR / "frames"


def capture(p, batch, index):
    bay, speed, view, *_ = SHOTS[index]
    p.reset(bay)
    if bay == "E":
        p.speed(speed)
    stage(p, f"{CENTER[bay]} 64 .5 {view}")
    time.sleep(.65)
    label = batch + str(index)
    path = DIR / (label + ".csv")
    length = samples(bay, 0, speed) + 61
    press(f"record {label} {length + 64}")
    press(f"burst {label} {length}", .13)
    n = p.send(f"lift call {bay} 1")
    trace, _ = p.arrived(bay, 1, n)
    status = p.status()
    landing(status, bay, 1, [NAME])
    report = analyze(trace, status, [NAME], speed)
    time.sleep(1.65)
    press("finish")
    wait_file(path)
    report.update(label=label, frames=length)
    log(f"Captured {label}: {bay} {speed}")
    return report


def fonts():
    folder = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    return [ImageFont.truetype(str(folder / name), size) for name, size in [
        ("msyhbd.ttc", 23), ("msyh.ttc", 17), ("consolab.ttf", 28), ("msyh.ttc", 14)]]


def caption(index, typefaces):
    bay, _, _, title, line = SHOTS[index]
    heading, text, _, small = typefaces
    panel = Image.new("RGBA", (960, 88), (14, 26, 27, 238))
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, 6, 87), fill="#ffbe56")
    draw.text((25, 23), bay + "   " + title, font=heading, fill="#ffe2a7", anchor="lm")
    draw.text((25, 60), line, font=text, fill="#faf6ed", anchor="lm")
    draw.text((933, 61), "本地脚底  ·  Observer", font=small, fill="#d0dfdc", anchor="rm")
    return panel


def encode(trips):
    typefaces = fonts()
    lines = (RESULTS / "compare-input.txt").read_text(encoding="utf8").splitlines()
    start = {tokens[2]: int(tokens[0]) + 1 for tokens in map(str.split, lines) if tokens[1] == "burst"}
    target = RESULTS / "rides.mp4"
    raw = []
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "960x540",
           "-r", "20", "-i", "-", "-an", "-c:v", "libx264", "-crf", "17", "-preset", "fast",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as video:
        for index, trip in enumerate(trips):
            label = trip["label"]
            with (DIR / (label + ".csv")).open() as source:
                heights = {int(r["client_tick"]): float(r["y"]) for r in csv.DictReader(source)}
            files = sorted(FRAMES.glob(label + "_*.rgba"))
            check(files and len(files) >= trip["frames"] * .45, f"Insufficient rendered frames for {label}")
            raw.extend(files)
            trip["captured"] = len(files)
            strip = caption(index, typefaces)
            current = None
            first_frame = int(files[0].stem.split("_")[-1])
            for i in range(trip["frames"]):
                # If a screenshot was missed, repeat the last real image with its own local Y sample.
                file = FRAMES / f"{label}_{i:03}.rgba"
                if file.exists() or current is None:
                    tick = start[label] + max(i, first_frame)
                    height = heights[tick]
                    img = Image.frombytes("RGBA", (960, 540), (file if file.exists() else files[0]).read_bytes())
                    panel = strip.copy()
                    draw = ImageDraw.Draw(panel)
                    draw.text((934, 23), f"Y {height:.3f}", font=typefaces[2], fill="#b3f4da", anchor="rm")
                    img.alpha_composite(panel, (0, 452))
                    current = img.tobytes()
                video.stdin.write(current)
            log(f"{label} {len(files)}/{trip['frames']} frames")
        video.stdin.close()
        check(video.wait() == 0, "ffmpeg failed")
    for f in raw:
        f.unlink()
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args()
    if not shutil.which("ffmpeg"):
        parser.error("ffmpeg is required")
    fonts()
    lab.prepare()
    if not args.skip_build:
        lab.build(args.offline)
    lab.deploy()
    observer = args_for_observer(width=960, height=540)
    result = dict(plugin_sha256=lab.digest(lab.PLUGIN), method="Observer first-person", trips=[], passed=False)
    batch = "cab_" + str(int(time.time())) + "_"
    try:
        with saved_stations(), Paper("compare") as p, attached(p, observer):
            press("hud off")
            for i in range(len(SHOTS)):
                result["trips"].append(capture(p, batch, i))
        save_inputs("compare")
        path = encode(result["trips"])
        result.update(passed=True, video=path.name, video_sha256=lab.digest(path))
        log(f"PASS seven ascents in {path}")
    finally:
        (RESULTS / "compare.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
