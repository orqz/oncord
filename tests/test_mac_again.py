# SPDX-License-Identifier: GPL-3.0-or-later
"""tools/ci/mac_again.py starts only the Mac jobs again that never got a machine."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools" / "ci"))
import mac_again

os.environ["GITHUB_REPOSITORY"] = "someone/something"
NOTE = "The job was not acquired by Runner of type hosted even after multiple attempts"


def job(id, conclusion="success", runner="GitHub Actions 5", label="ubuntu-latest"):
    return {"id": id, "name": f"job {id}", "conclusion": conclusion, "runner_name": runner, "labels": [label]}


def run(attempts, notes=NOTE, newest=7):
    """The jobs started again, if each attempt ends with the next of `attempts`."""
    again, at = [], [0]

    def api(path, *args):
        if path.endswith("/rerun"):
            assert args == ("--method", "POST")
            again.append(int(path.split("/")[2]))
            at[0] += 1
            return None
        if path.startswith("check-runs/"):
            return [{"message": notes}] if notes else []
        if "/jobs?" in path:
            return {"jobs": attempts[at[0]]}
        if path.startswith("actions/workflows/"):
            return {"workflow_runs": [{"id": newest}]}
        return {"id": 7, "status": "completed", "workflow_id": 3, "head_branch": "main"}

    mac_again.api, mac_again.time.sleep, kept = api, lambda _s: None, mac_again.time.sleep
    try:
        mac_again.main("7")
    finally:
        mac_again.time.sleep = kept
    return again


missed = job(2, "cancelled", "", "macos-26")
fine = [job(1), job(3, label="macos-26")]
assert run([[job(1), missed], [job(1), {**missed, "id": 4}], fine]) == [2, 4], "until it gets a Mac"
assert run([fine]) == []
assert run([[job(1, "failure"), job(2, "failure", label="macos-26")]]) == [], "it ran and failed"
assert run([[missed]], notes="") == [], "stopped by hand"
assert run([[job(2, "cancelled", "")]]) == [], "not a Mac"
assert run([[missed]], newest=8) == [], "there is a newer beta"
mac_again.KEEP_TRYING = 0
assert run([[missed]]) == []
print("mac again ok")
