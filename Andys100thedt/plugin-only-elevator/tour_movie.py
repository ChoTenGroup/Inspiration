"""Title and time a continuous, silent Observer recording."""
from __future__ import annotations

import csv
import shutil
import subprocess

from PIL import Image, ImageDraw

import lab
from compare import FRAMES, fonts
from observer import DIR
from rig import RESULTS, check, log

STOPS = {
    "lobby": ("第三卷扬试验间", "从大厅往西走。液压台停在地坪，供油阀关着。"),
    "shaft": ("西侧旧井", "两段竖梯之间，停着一间已经不动的轿厢。"),
    "car": ("旧轿厢", "脚下是原来的踏板。再爬一段就能上桥。"),
    "top": ("上层出口", "向右绕过钢索，从另一侧回到检修桥。"),
    "bridge": ("检修桥", "沿桥向东。桥面从地坪上方 5 格降到 4.5 格。"),
    "stations": ("经过 C 台", "走过几处梯口，最远处才是要恢复供油的 E 台。"),
    "call": ("E 台上层", "先试门右侧的呼梯按钮。"),
    "isolated": ("隔离", "有电，供油阀却关着。刚才的呼叫没有登记。"),
    "wall": ("穿过砖墙", "手轮藏在桥东端的小房间里。"),
    "valve": ("供油恢复", "回到上层门口再按一次。"),
    "recall": ("再次呼梯", "站在门外，从右侧操作。"),
    "ascent": ("等候液压台", "另一位原版玩家站在地坪的台面上，正在随台上升。"),
    "pickup": ("会合", "门开了。走到同伴右边，一起下楼。"),
    "inside": ("台内按钮", "看向标尺立柱，按下「下行」。"),
    "descent": ("双人下行", "慢档回到地坪。脚下靠重力跟随回收的支撑面。"),
    "exit": ("走出层门", "穿过黄黑线，从桥下返回大厅。"),
    "home": ("回到起点", "整条路线从大厅出发，经过旧井、检修桥、阀室和液压台。"),
}


def prepare():
    if not shutil.which("ffmpeg"):
        raise SystemExit("Install FFmpeg first.")
    fonts()
    if shutil.disk_usage(lab.ROOT).free < 8 * 1024**3:
        raise SystemExit("Allow 8 GiB for uncompressed frames.")


def encode(report, *, label="tour", stops=STOPS, minimum=1600, pedestrian=False):
    name = report["batch"]
    lines = (RESULTS / f"{label}-input.txt").read_text(encoding="utf8").splitlines()
    start = end = None
    scenes = {}
    for entry in lines:
        at, event, *args = entry.split()
        if event == "burst":
            start = int(at) + 1
        if event == "cut":
            end = int(at)
        if event == "slate":
            scenes[int(at)] = args[0]
    check(start and end and minimum < end - start < 3200 and list(scenes.values()) == list(stops), scenes)
    with (DIR / (name + ".csv")).open() as source:
        coords = {int(r["client_tick"]): (float(r["x"]), float(r["y"])) for r in csv.DictReader(source)}
    files = sorted(FRAMES.glob(name + "_*.rgba"))
    check(len(files) >= (end - start) * .45, f"Insufficient rendered frames: {len(files)}")
    output = RESULTS / f"{label}.mp4"
    report["chapters"] = {key: round((t-start)/20, 2) for t, key in scenes.items()}
    head, body, mono, tiny = fonts()
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "960x540",
           "-r", "20", "-i", "-", "-an", "-c:v", "libx264", "-crf", "17", "-preset", "fast",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
    first = start + int(files[0].stem.split("_")[-1])
    captured = 0
    chapter = next(iter(stops))
    cached = None
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as video:
        for tick in range(start, end):
            chapter = scenes.get(tick, chapter)
            path = FRAMES / f"{name}_{tick-start:03}.rgba"
            if path.exists() or cached is None:
                if path.exists():
                    captured += 1
                img = Image.frombytes("RGBA", (960, 540), (path if path.exists() else files[0]).read_bytes())
                panel = Image.new("RGBA", (960, 88), (14, 26, 27, 238))
                draw = ImageDraw.Draw(panel)
                draw.rectangle((0, 0, 6, 87), fill="#ffbe56")
                title, line = stops[chapter]
                draw.text((25, 23), title, font=head, fill="#ffe2a7", anchor="lm")
                draw.text((25, 60), line, font=body, fill="#faf6ed", anchor="lm")
                x, y = coords[max(first, tick)]
                position = f"X {x:.2f}   Y {y:.1f}" if pedestrian else f"Y {y:.3f}"
                caption = "行人视角  ·  Observer" if pedestrian else "检修员视角  ·  Observer"
                draw.text((933, 23), position, font=mono, fill="#b3f4da", anchor="rm")
                draw.text((933, 61), caption, font=tiny, fill="#d0dfdc", anchor="rm")
                draw.rectangle((0, 85, round((tick-start)*960/(end-start)), 87), fill="#ffbe56")
                img.alpha_composite(panel, (0, 452))
                cached = img.tobytes()
            video.stdin.write(cached)
        video.stdin.close()
        check(video.wait() == 0, "ffmpeg failed")
    report.update(video=output.name, video_sha256=lab.digest(output), captured=captured, frames=end-start)
    log(f"Captured {captured}/{end-start} frames, {output.name}")
    for path in files:
        path.unlink()
