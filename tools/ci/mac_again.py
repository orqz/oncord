# SPDX-License-Identifier: GPL-3.0-or-later
"""Starts a run's Mac jobs again that never got a machine (.github/workflows/mac-again.yml): python
tools/ci/mac_again.py RUN_ID

GitHub gives up on such a job after about 15 minutes, and the whole run then counts as failed.
"""

import json
import os
import subprocess
import sys
import time

KEEP_TRYING = 5 * 3600  # seconds; a job may take 6 hours
POLL = 60


def api(path, *args):
    out = subprocess.run(
        ["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{path}", *args],
        check=True,
        capture_output=True,
        encoding="utf-8",
    ).stdout
    return json.loads(out) if out.strip() else None


def no_machine(job):
    if job["conclusion"] not in ("cancelled", "failure") or job["runner_name"]:
        return False
    if not any("macos" in label for label in job["labels"]):
        return False
    notes = api(f"check-runs/{job['id']}/annotations")
    return any("not acquired" in note["message"] for note in notes)


def is_newest(run):
    """An older beta started again would stop the newer one."""
    runs = api(f"actions/workflows/{run['workflow_id']}/runs?branch={run['head_branch']}&per_page=1")
    return runs["workflow_runs"][0]["id"] == run["id"]


def main(run_id):
    end = time.monotonic() + KEEP_TRYING
    while time.monotonic() < end:
        run = api(f"actions/runs/{run_id}")
        if run["status"] == "completed":
            missed = [job for job in api(f"actions/runs/{run_id}/jobs?per_page=100")["jobs"] if no_machine(job)]
            if not missed:
                print("no job is waiting for a Mac")
                return
            if not is_newest(run):
                print("there is a newer run")
                return
            print("again:", missed[0]["name"], flush=True)
            api(f"actions/jobs/{missed[0]['id']}/rerun", "--method", "POST")
        time.sleep(POLL)
    print("still no Mac: start the job again by hand later")


if __name__ == "__main__":
    main(sys.argv[1])
