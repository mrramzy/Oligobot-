"""Start the laptop bot from a desktop shortcut and prevent duplicate launches."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import os
from pathlib import Path
import runpy
import sys


def main():
    import msvcrt

    root = Path(__file__).resolve().parents[1]
    logs = root / "logs"
    logs.mkdir(exist_ok=True)
    with (logs / "windows-launcher.lock").open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        with (logs / f"desktop-bot-{stamp}.log").open("a", encoding="utf-8", buffering=1) as output:
            with redirect_stdout(output), redirect_stderr(output):
                os.chdir(root)
                sys.path.insert(0, str(root))
                app = root / "app.py"
                sys.argv = [str(app)]
                runpy.run_path(str(app), run_name="__main__")


if __name__ == "__main__":
    main()
