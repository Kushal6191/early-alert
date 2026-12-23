import os
import subprocess
import sys

import pytest
from packaging.requirements import Requirement

from data.store import ROOT
from runtime import THREAD_SETTINGS, check_python


@pytest.mark.parametrize("minor", [10, 11, 12, 13, 14])
def test_supported_python(minor):
    if 11 <= minor <= 13:
        check_python((3, minor))
    else:
        with pytest.raises(SystemExit):
            check_python((3, minor))


def test_lock_covers_full_dependency_list():
    def pins(name):
        result = {}
        for line in (ROOT / name).read_text(encoding="utf-8").splitlines():
            if not line or line.startswith(("#", "-")):
                continue
            item = Requirement(line)
            specs = list(item.specifier)
            assert len(specs) == 1 and specs[0].operator == "==" and "*" not in specs[0].version
            assert item.name not in result
            result[item.name] = (specs[0].version, str(item.marker))
        return result

    actual = pins("requirements.txt")
    assert actual == pins("constraints.txt")
    assert {"numpy", "scipy", "scikit-learn", "threadpoolctl", "joblib"} <= actual.keys()


def test_import_overrides_inherited_parallelism():
    code = """
import os
import riskengine.ranking
from runtime import THREAD_SETTINGS
from threadpoolctl import threadpool_info
assert all(os.environ[key] == "1" for key in THREAD_SETTINGS)
assert all(pool["num_threads"] == 1 for pool in threadpool_info()
           if pool["user_api"] in ("openmp", "blas"))
"""
    env = {**os.environ, **dict.fromkeys(THREAD_SETTINGS, "4")}
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, check=True)
