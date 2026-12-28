"""Test-only lifecycle for one local Paper instance and the clients it starts."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import re
import subprocess
import threading
import time
import urllib.request

import lab

RESULTS = lab.ROOT / "build/verification"
DATA = lab.RUN / "plugins/LiftLab"
TRACES = DATA / "traces"
CENTER = dict(A=-14.5, B=-4.5, C=5.5, D=15.5, E=25.5)
SPEEDS = ("NORMAL", "SLOW", "PULSE")
RED = re.compile(r"\[LiftLab\].*(?:Emergency stop|Unable to save|aborted)|"
                 r"moved too (?:quickly|wrongly)|moved wrongly|was kicked for floating|"
                 r"Could not pass event|generated an exception|ERROR\].*LiftLab|[Ll]ost seat")


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def feet(bay, floor):
    return 64 + (5 if bay == "A" else 4.5) * floor


def samples(bay, start, speed="NORMAL"):
    # Departure, motion and settling, through the moment the doors start opening.
    if bay != "E":
        return 85
    return {"NORMAL": (85, 121), "SLOW": (146, 148), "PULSE": (205, 148)}[speed][int(start)]


@contextmanager
def saved_stations():
    """Preserve the user's saved landings and breaker settings across an experiment."""
    path = DATA / "config.yml"
    before = path.read_bytes() if path.exists() else None
    try:
        yield
    finally:
        if before is not None:
            path.write_bytes(before)
        else:
            path.unlink(missing_ok=True)


def log(text):
    print(time.strftime("[%H:%M:%S]"), text, flush=True)


class Paper:
    def __init__(self, label="suite", *, gantry=False, multi=False, middle=66.5, pulse=False):
        RESULTS.mkdir(parents=True, exist_ok=True)
        self.clients = {}
        self.lines = []
        self.label = label
        self.gantry = gantry
        self.multi = multi
        self.middle = float(middle)
        self.pulse = pulse
        self.process = None

    def _read(self):
        with self.process.stdout as source, (RESULTS / (self.label + ".log")).open("w", encoding="utf8") as out:
            for line in source:
                line = re.sub(r"\x1b\[[\d;]*m", "", line).strip()
                print(line, file=out, flush=True)
                self.lines.append(line)

    def __enter__(self):
        self.process = subprocess.Popen(lab.server_command(self.gantry, self.multi, self.middle, self.pulse), cwd=lab.RUN,
                                        encoding="utf8", errors="replace",
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        try:
            self.wait("LAB_READY version=26.2", 0, 125)
            self.wait("Done (", 0, 25)
            if self.gantry:
                self.wait("GANTRY_READY", 0, 3)
            if self.multi:
                self.wait(f"MULTI_READY floors=64,{self.middle},68.5", 0, 3)
            check(any("Paper version 26.2-133-" in line for line in self.lines), "Unexpected Paper build")
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(lab.PACK_URL, timeout=5) as response:
                check(hashlib.sha1(response.read()).hexdigest() == lab.digest(lab.PACK, "sha1"), "Pack HTTP mismatch")
            log(f"Paper ready. Console saved to {self.label}.log")
            return self
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.process.poll() is None:
            try:
                self.send("stop")
                self.process.wait(timeout=70)
            except (OSError, subprocess.TimeoutExpired):
                self.process.terminate()
                self.process.wait(timeout=15)
        self.reader.join(timeout=3)
        for child in self.clients.values():
            if child.poll() is None:
                # Only our own isolated test JVM. The game has already left the server.
                child.terminate()
                child.wait(timeout=15)
        self.process.stdin.close()
        log(f"Paper exited {self.process.returncode}. Closed owned test processes.")

    def __exit__(self, kind, value, traceback):
        self.close()
        if kind is None:
            check(self.process.returncode == 0, "Abnormal Paper shutdown")
            issues = [line for line in self.lines if RED.search(line)]
            self.check_log(issues)

    def check_log(self, issues):
        check(not issues, "\n".join(issues))

    def send(self, *commands):
        n = len(self.lines)
        self.process.stdin.write("\n".join(commands) + "\n")
        self.process.stdin.flush()
        return n

    def wait(self, text, start, timeout=15):
        deadline = time.monotonic() + timeout
        i = start
        while time.monotonic() < deadline:
            while i < len(self.lines):
                if text in self.lines[i]:
                    return i
                i += 1
            if self.process.poll() is not None:
                break
            time.sleep(.02)
        raise TimeoutError(f"Did not see {text!r}. Last lines:\n" + "\n".join(self.lines[-10:]))

    def status(self):
        n = self.send("lift status")
        last = self.wait("RUNTIME tagged=", n, 8)
        rows = {}
        for line in self.lines[n:last + 1]:
            m = re.search(r"(?:LAB ([A-E]) |BODY (\w+) |(RUNTIME) )(.+)", line)
            if m:
                key = m[1] or m[2] or m[3]
                rows[key] = dict(entry.split("=", 1) for entry in m[4].split())
        check("RUNTIME" in rows and set(CENTER).issubset(rows), f"Status not parsed: {rows}")
        return rows

    def reset(self, bays="ABCDE"):
        self.send(*(f"lift reset {b} 0" for b in bays))
        for b, row in self.status().items():
            if b in bays:
                check(row["floor"] == "0" and row["power"] == "true", row)

    def speed(self, speed):
        n = self.send("lift speed E " + speed.lower())
        self.wait("SPEED E " + speed, n, 2)
        check(self.status()["E"]["speed"] == speed, "Speed was not set")

    def stage(self, bay, floor, names, delay=.65):
        coords = []
        for i, name in enumerate(names):
            x = CENTER[bay] if len(names) == 1 else CENTER[bay] + (i - .5) * 1.34
            coords.append(f"tp {name} {x} {feet(bay, floor)} 0.5 180 0")
        self.send(*coords)
        time.sleep(delay)
        rows = self.status()
        for name in names:
            check(name in rows, f"{name} did not join")
            check(abs(float(rows[name]["y"]) - feet(bay, floor)) < .08, f"Failed staging: {rows[name]}")
        check(rows[bay]["phase"] == "OPEN" and int(rows[bay]["floor"]) == floor, rows[bay])
        check(rows[bay]["blocked"] == "false", rows[bay])

    def arrived(self, bay, floor, start, timeout=18):
        idx = self.wait(f"PHASE {bay} OPEN floor={floor}", start, timeout)
        m = [re.search(fr"TRACE ({bay}-[01]-\d+) complete", line) for line in self.lines[start:idx + 1]]
        ids = [match[1] for match in m if match]
        check(len(ids) == 1, f"Expected 1 completed trace, saw {ids}")
        return TRACES / (ids[0] + ".csv"), idx
