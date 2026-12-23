"""Start the dashboard using the exact project dependencies."""

import os
import subprocess
import sys
import venv
from pathlib import Path

from runtime import check_python, single_thread

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def main():
    check_python()
    single_thread()
    os.chdir(ROOT)
    if not PYTHON.exists():
        venv.create(ENV, with_pip=True)

    # Inspect the environment itself so an upgrade or a manual pip change cannot
    # bypass the lock via a stale installation marker.
    status = subprocess.run([PYTHON, ROOT / "runtime.py"], check=False).returncode
    if status == 2:
        subprocess.run([PYTHON, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
        subprocess.run([PYTHON, "-m", "pip", "check"], check=True)
        subprocess.run([PYTHON, ROOT / "runtime.py"], check=True)
    elif status:
        raise SystemExit(status)
    os.execv(
        str(PYTHON), [str(PYTHON), "-m", "streamlit", "run", "app/dashboard.py", *sys.argv[1:]]
    )


if __name__ == "__main__":
    main()
