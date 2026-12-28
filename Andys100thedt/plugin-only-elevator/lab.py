"""Private Paper 26.2 sandbox. Python 3.11+ and JDK 25. No production world or player data."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "run"
LOCAL = ROOT / ".local"
PAPER = "bf1dcf627364f8a631ab15250d240eb5a8e89faaac523b391e1c61367fce9ff1"
MC_SERVER = "823e2250d24b3ddac457a60c92a6a941943fcd6a"
JAVA_BIN = "java.exe" if os.name == "nt" else "java"
SOURCE = Path(os.getenv("PAPER_SOURCE", "D:/ChoTenTech/run"))
GRADLE_HOME = Path(os.getenv("GRADLE_USER_HOME", Path.home() / ".gradle"))
PACK = ROOT / "build/distributions/lift-lab-26.2.zip"
PLUGIN = ROOT / "build/libs/LiftLab.jar"
GANTRY = ROOT / "build/libs/GantryLab.jar"
MULTI = ROOT / "build/libs/MultiStopLab.jar"
ADDR = "127.0.0.1:25672"
PACK_URL = "http://127.0.0.1:25673/lift.zip"
PACK_ID = "1cd306cd-ce30-4a3b-aca2-f3f03f886dfa"


def digest(file: Path, algorithm="sha256") -> str:
    with file.open("rb") as f:
        return hashlib.file_digest(f, algorithm).hexdigest()


def verify(file: Path, expected: str) -> None:
    if digest(file, "sha1" if len(expected) == 40 else "sha256") != expected:
        raise SystemExit(f"Version or checksum mismatch: {file}")


def jdk() -> Path:
    paths = [Path(os.environ[k]) for k in ("LIFT_JDK", "JAVA_HOME") if k in os.environ]
    paths += list((GRADLE_HOME / "jdks").glob("*25*"))
    if java := shutil.which("javac"):
        paths.append(Path(java).resolve().parent.parent)
    for home in paths:
        if (home / "bin" / JAVA_BIN).is_file() and (home / "release").is_file():
            if 'JAVA_VERSION="25' in (home / "release").read_text():
                return home.resolve()
    raise SystemExit("Set LIFT_JDK to the root of JDK 25.")


def prepare() -> None:
    if RUN.resolve() != RUN or LOCAL.resolve() != LOCAL:
        raise SystemExit("run/ and .local/ must be private to this checkout.")
    RUN.mkdir(exist_ok=True)
    LOCAL.mkdir(exist_ok=True)
    marker = RUN / ".lift-lab"
    if marker.exists() and marker.read_text().strip() != "26.2-133":
        raise SystemExit("Unrecognized run/.lift-lab marker.")
    if not marker.exists() and any(p.name not in {"paper.jar", "eula.txt"} for p in RUN.iterdir()):
        raise SystemExit("Use an empty run/ directory dedicated to LiftLab.")
    if not marker.exists():
        marker.write_text("26.2-133\n")
    jar = RUN / "paper.jar"
    matching = (SOURCE / "paper.jar").is_file() and digest(SOURCE / "paper.jar") == PAPER
    if not jar.is_file():
        if matching:
            shutil.copyfile(SOURCE / "paper.jar", jar)
        else:
            url = f"https://fill-data.papermc.io/v1/objects/{PAPER}/paper-26.2-133.jar"
            request = urllib.request.Request(url, headers={"User-Agent": "LiftLab/0.1 (https://github.com/ChoTenGroup/Inspiration)"})
            with urllib.request.urlopen(request, timeout=60) as stream, jar.with_suffix(".tmp").open("wb") as out:
                shutil.copyfileobj(stream, out)
            verify(jar.with_suffix(".tmp"), PAPER)
            jar.with_suffix(".tmp").replace(jar)
    verify(jar, PAPER)
    # Only the matching Paper runtime, never the source's plugins, settings or saved worlds.
    if matching:
        for item in ("libraries", "versions/26.2"):
            if (SOURCE / item).is_dir() and not (RUN / item).exists():
                shutil.copytree(SOURCE / item, RUN / item)
        mojang = "cache/mojang_26.2.jar"
        if (SOURCE / mojang).is_file() and not (RUN / mojang).exists():
            verify(SOURCE / mojang, MC_SERVER)
            (RUN / "cache").mkdir(exist_ok=True)
            shutil.copyfile(SOURCE / mojang, RUN / mojang)
    if (RUN / "cache/mojang_26.2.jar").is_file():
        verify(RUN / "cache/mojang_26.2.jar", MC_SERVER)
    (RUN / "plugins").mkdir(exist_ok=True)
    print(f"Paper 26.2 #133   {jar}\nJDK 25           {jdk()}", flush=True)


def build(offline=False) -> None:
    suffix = ".bat" if os.name == "nt" else ""
    cached = list((GRADLE_HOME / "wrapper/dists/gradle-9.4.1-bin").glob("*/gradle-9.4.1/bin/gradle" + suffix))
    launcher = cached[0] if cached else ROOT / ("gradlew" + suffix)
    args = [str(launcher), "--console=plain", "build"]
    if offline:
        args.append("--offline")
    subprocess.run(args, cwd=ROOT, env=dict(os.environ, JAVA_HOME=str(jdk())), check=True)


def deploy() -> None:
    import zipfile
    for port in (25672, 25673):
        try:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", port))
        except OSError as ex:
            raise SystemExit(f"Port {port} is busy. Stop the previous lab before deploying.") from ex
    with zipfile.ZipFile(PLUGIN) as jar:
        if jar.read(PACK.name) != PACK.read_bytes():
            raise SystemExit("Pack and plugin do not match. Rebuild.")
    eula = RUN / "eula.txt"
    if not eula.is_file() or "eula=true" not in eula.read_text().lower().splitlines():
        raise SystemExit("Read https://aka.ms/MinecraftEULA and supply your accepted run/eula.txt.")
    # Both listening endpoints, including the pack HTTP endpoint, stay on loopback.
    (RUN / "server.properties").write_text(f"""# Generated by lab.py for this sandbox only.
server-ip=127.0.0.1
server-port=25672
motd=L3 / Hoist Room    Paper 26.2
level-name=lift_lab
level-type=minecraft:flat
generator-settings={{"layers":[{{"block":"minecraft:bedrock","height":1}}],"biome":"minecraft:plains"}}
generate-structures=false
gamemode=adventure
force-gamemode=true
difficulty=normal
hardcore=false
pvp=false
view-distance=5
simulation-distance=4
spawn-protection=0
online-mode=false
enforce-secure-profile=false
prevent-proxy-connections=false
enable-query=false
enable-rcon=false
management-server-enabled=false
max-players=8
allow-flight=false
pause-when-empty-seconds=-1
resource-pack={PACK_URL}
resource-pack-sha1={digest(PACK, 'sha1')}
resource-pack-id={PACK_ID}
require-resource-pack=false
""", encoding="ascii")
    shutil.copyfile(PLUGIN, RUN / "plugins/LiftLab.jar")
    print(f"LiftLab SHA256 {digest(PLUGIN)}\nPack SHA1      {digest(PACK, 'sha1')}", flush=True)


def server_command(gantry=False, multi=False, middle=66.5, pulse=False) -> list[str]:
    if middle not in (66, 66.5):
        raise SystemExit("Use a middle landing at 66 or 66.5.")
    if gantry and not GANTRY.is_file():
        raise SystemExit("Build GantryLab.jar first with python lab.py build.")
    if multi and not MULTI.is_file():
        raise SystemExit("Build MultiStopLab.jar first with python lab.py build.")
    return [str(jdk() / "bin" / JAVA_BIN), "-Xms512m", "-Xmx2048m", "-XX:ActiveProcessorCount=4",
            "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8",
            "-Doshi.os.windows.hkeyperfdata=false",
            "-Dterminal.jline=false", "-Dterminal.ansi=false",
            "-Dliftlab.sandbox=true", f"-Dliftlab.middle={middle}", f"-Dliftlab.multiPulse={str(pulse).lower()}",
            "-jar", "paper.jar", "--nogui",
            *(["--add-plugin", str(GANTRY)] if gantry else []),
            *(["--add-plugin", str(MULTI)] if multi else [])]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "build", "server", "deploy"])
    parser.add_argument("--offline", action="store_true", help="Gradle cached dependencies only")
    parser.add_argument("--skip-build", action="store_true", help="Run the already built jar + pack")
    parser.add_argument("--gantry", action="store_true", help="Also open the optional crossing annex with /gantry")
    parser.add_argument("--multi", action="store_true", help="Open the three-stop hoist with /multilift")
    parser.add_argument("--multi-pulse", action="store_true", help="Open M with a longer, pulsed ascent")
    parser.add_argument("--middle", type=float, choices=(66, 66.5), default=66.5, help="M landing height (default 66.5)")
    args = parser.parse_args()
    if args.action != "build":
        prepare()
    if args.action == "build" or (args.action in ("server", "deploy") and not args.skip_build):
        build(args.offline)
    if args.action in ("server", "deploy"):
        deploy()
    if args.action == "server":
        print(f"Join {ADDR} with Minecraft Java 26.2. Type stop here to shut down.", flush=True)
        sys.exit(subprocess.call(server_command(args.gantry, args.multi or args.multi_pulse, args.middle,
                                                args.multi_pulse), cwd=RUN))


if __name__ == "__main__":
    main()
