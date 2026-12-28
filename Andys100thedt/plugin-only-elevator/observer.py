"""Optional test harness for keyboard/visual QA. Never used for stock-client acceptance runs."""
import argparse
from contextlib import contextmanager
import time
import os
import subprocess
import sys

from lab import LOCAL, ROOT, jdk
from vanilla import command

DIR = LOCAL / "Observer"


def args_for_observer(pack=True, *, lagged=False, width=1280, height=720):
    _, args = command(3, pack, width, height, observer=True, lagged=lagged)
    classes = LOCAL / "observer-classes"
    classes.mkdir(parents=True, exist_ok=True)
    index = args.index("-cp") + 1
    source = ROOT / "tools/Observer.java"
    subprocess.run([str(jdk() / "bin/javac.exe"), "-encoding", "UTF-8", "-proc:none",
                    "-classpath", args[index], "-d", str(classes), str(source)], check=True)
    args[index] = args[index] + os.pathsep + str(classes)
    args[index + 1] = "Observer"
    return args


def send(line):
    """Only controls Observer.java inside its own local test JVM."""
    deadline = time.monotonic() + 3
    while (DIR / "observer.in").exists():
        if time.monotonic() > deadline:
            raise TimeoutError("Observer did not consume the preceding input.")
        time.sleep(.02)
    tmp = DIR / "observer.tmp"
    tmp.write_text(line, encoding="utf8")
    tmp.replace(DIR / "observer.in")


@contextmanager
def attached(server, args):
    """Run the test driver for one visit. The Paper rig owns shutdown if this fails."""
    n = len(server.lines)
    with (DIR / "console.log").open("w", encoding="utf8") as output:
        child = subprocess.Popen(args, cwd=DIR, stdout=output, stderr=subprocess.STDOUT)
    server.clients["LiftObserver"] = child
    server.wait("JOIN LiftObserver", n, 100)
    time.sleep(1.7)
    try:
        yield
    finally:
        if child.poll() is None:
            send("stop")
            child.wait(timeout=12)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="*")
    parser.add_argument("--no-pack", action="store_true")
    opts = parser.parse_args()
    if opts.action:
        send(" ".join(opts.action))
    else:
        args = args_for_observer(not opts.no_pack)
        with (DIR / "console.log").open("w", encoding="utf8") as output:
            sys.exit(subprocess.call(args, cwd=DIR, stdout=output, stderr=subprocess.STDOUT))
