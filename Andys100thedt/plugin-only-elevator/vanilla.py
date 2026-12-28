"""Launch an isolated *stock* 26.2 instance against the local lab, without touching launcher accounts."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import urllib.request
import uuid

from lab import ADDR, LOCAL, digest, jdk, verify

GAME = Path(os.getenv("MC_HOME", "D:/.minecraft")).resolve()
MANIFEST = "fee09fdb5a5345b3299abdf8c3bf3510ecbb145a"
CLIENT = "2dc72797acbc1b63fc16a11c4ac393605f453754"
# Earlier official releases of the same 26.2 profile use the same index number.
INSTALLED_INDEX = "3c3870c9175c45348c8549855958e59e674a80d3"


def fetch(path: Path, url: str, sha: str) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print("Caching", path.name, flush=True)
        with urllib.request.urlopen(url, timeout=45) as source:
            data = source.read()
        tmp = path.with_suffix(".part")
        tmp.write_bytes(data)
        verify(tmp, sha)
        tmp.replace(path)
    verify(path, sha)
    return path


def classpath() -> list[Path]:
    manifest = fetch(LOCAL / "26.2.json", f"https://piston-meta.mojang.com/v1/packages/{MANIFEST}/26.2.json", MANIFEST)
    profile = json.loads(manifest.read_bytes())
    jar = GAME / "versions/26.2/26.2.jar"
    verify(jar, CLIENT)
    index = digest(GAME / "assets/indexes/32.json", "sha1")
    if index not in (INSTALLED_INDEX, profile["assetIndex"]["sha1"]):
        raise SystemExit(f"Check your 26.2 asset index 32: {index}")
    libs = []
    for lib in profile["libraries"]:
        rules = lib.get("rules", [])
        if rules and not any(r["action"] == "allow" and r["os"]["name"] == "windows" for r in rules):
            continue
        if lib["name"].endswith(("-windows-arm64", "-windows-x86")):
            continue
        a = lib["downloads"]["artifact"]
        local = GAME / "libraries" / a["path"]
        if not local.is_file():
            local = fetch(LOCAL / "libraries" / a["path"], a["url"], a["sha1"])
        verify(local, a["sha1"])
        libs.append(local)
    print(f"Verified 26.2 release {CLIENT}, {len(libs)} libraries, asset index 32 {index}", flush=True)
    return libs + [jar]


def server_list(accept_pack: bool, address: str = ADDR) -> bytes:
    """One NBT entry, local server only. The player's normal servers.dat is never read."""
    def string(value: str) -> bytes:
        return struct.pack(">H", len(value)) + value.encode("ascii")
    return (b"\x0a\x00\x00\x09" + string("servers") + b"\x0a\x00\x00\x00\x01" +
            b"\x08" + string("name") + string("Lift Lab") + b"\x08" + string("ip") + string(address) +
            b"\x01" + string("acceptTextures") + bytes([accept_pack]) + b"\0\0")


def command(slot: int, accept_pack: bool = True, width=1152, height=648, *, observer=False,
            lagged=False) -> tuple[Path, list[str]]:
    paths = classpath()
    address = "127.0.0.1:25674" if lagged else ADDR
    visitor = not observer and slot == 3
    name = "LiftObserver" if observer else "LiftVisitor" if visitor else f"LiftTest{slot}"
    folder = LOCAL / ("Observer" if observer else name)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "servers.dat").write_bytes(server_list(accept_pack, address))
    options = folder / "options.txt"
    if not options.exists():
        options.write_text(f"""version:4903
lang:zh_cn
onboardAccessibility:false
tutorialStep:none
guiScale:2
pauseOnLostFocus:false
rawMouseInput:false
enableVsync:false
maxFps:{75 if visitor else 45}
renderDistance:5
simulationDistance:5
autoJump:false
soundCategory_music:0.0
soundCategory_master:{0.35 if visitor else 0.0}
entityShadows:true
resourcePacks:[]
""", encoding="utf8")
    args = [str(jdk() / "bin/javaw.exe"), "-Xms384m", "-Xmx1536m", "-XX:ActiveProcessorCount=4",
            "--sun-misc-unsafe-memory-access=allow", "--enable-native-access=ALL-UNNAMED",
            "-Dfile.encoding=UTF-8", "-Doshi.os.windows.hkeyperfdata=false",
            f"-Dorg.lwjgl.system.SharedLibraryExtractPath={folder / 'natives/lwjgl'}",
            f"-Djna.tmpdir={folder / 'natives/jna'}", f"-Dio.netty.native.workdir={folder / 'natives/netty'}",
            "-cp", os.pathsep.join(map(str, paths)), "net.minecraft.client.main.Main",
            "--version", "26.2", "--versionType", "release", "--gameDir", str(folder),
            "--assetsDir", str(GAME / "assets"), "--assetIndex", "32",
            "--username", name, "--uuid", uuid.uuid5(uuid.NAMESPACE_DNS, f"{name}.localhost").hex,
            "--accessToken", "0", "--width", str(width), "--height", str(height),
            "--quickPlayMultiplayer", address]
    return folder, args


def launch(slot, accept_pack=True, width=1152, height=648, *, lagged=False):
    folder, args = command(slot, accept_pack, width, height, lagged=lagged)
    with (folder / "console.log").open("w", encoding="utf8") as log:
        child = subprocess.Popen(args, cwd=folder, stdout=log, stderr=subprocess.STDOUT)
    print(f"{folder.name} pid={child.pid}  {folder}", flush=True)
    return child


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", type=int, choices=[1, 2, 3], nargs="?", default=1)
    parser.add_argument("--no-pack", action="store_true")
    parser.add_argument("--verify", action="store_true")
    options = parser.parse_args()
    if options.verify:
        classpath()
    else:
        sys.exit(launch(options.slot, not options.no_pack).wait())
