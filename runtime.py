"""Process settings shared by the launcher, evaluator and tests."""

import os
import sys

THREAD_SETTINGS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "BLIS_NUM_THREADS",
    "LOKY_MAX_CPU_COUNT",
)


def single_thread():
    # Override inherited worker counts before NumPy and scikit-learn initialize.
    for key in THREAD_SETTINGS:
        os.environ[key] = "1"


def check_python(version=None):
    version = tuple((version or sys.version_info)[:2])
    if version not in ((3, 11), (3, 12), (3, 13)):
        raise SystemExit(f"Early Alert supports Python 3.11–3.13. Found {version[0]}.{version[1]}.")


def matches_lock():
    """Check active platform pins, including transitive packages."""
    from importlib.metadata import PackageNotFoundError, version
    from pathlib import Path

    try:
        from packaging.requirements import Requirement
    except ImportError:
        return False
    root = Path(__file__).resolve().parent
    for filename in ("requirements.txt", "constraints.txt"):
        for line in (root / filename).read_text(encoding="utf-8").splitlines():
            if not line or line.startswith(("#", "-")):
                continue
            item = Requirement(line)
            if item.marker is None or item.marker.evaluate():
                try:
                    if version(item.name) not in item.specifier:
                        return False
                except PackageNotFoundError:
                    return False
    return True


if __name__ == "__main__":
    check_python()
    raise SystemExit(0 if matches_lock() else 2)
