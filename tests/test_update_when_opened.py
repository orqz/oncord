# SPDX-License-Identifier: GPL-3.0-or-later
"""When core/updater.py looks for a new version: soon after Discord is opened, but at most every 10 minutes. With a
pretend clock."""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
import updater

updater.UPDATE_DIR = Path(tempfile.mkdtemp(prefix="oncord-opened-"))
updater.OPENED = updater.UPDATE_DIR / "opened"
updater.LAST_CHECK = updater.UPDATE_DIR / "last-check.json"
CURRENT = updater.current_version()
updater.git_click = lambda: False  # it would ask GitHub which commit that version is
START = 1_800_000_000


class End(Exception):
    pass


class Clock:
    def __init__(self, now):
        self.now = now

    def __getattr__(self, name):
        return getattr(updater_time, name)

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        if self.now > self.end:
            raise End


updater_time = updater.time


def run(start, seconds, opened=(), latest=CURRENT):
    """A proxy that runs from start on, and when Discord is opened -> the seconds at which GitHub was asked. latest:
    its answer."""
    clock = Clock(START + start)
    clock.end = clock.now + seconds
    asked, times = [], [START + t for t in opened]
    real_sleep = clock.sleep

    def sleep(s):
        real_sleep(s)
        for t in [t for t in times if t <= clock.now]:
            times.remove(t)
            updater.OPENED.write_text(
                updater.OPENED.read_text(encoding="utf-8") + "x" if updater.OPENED.exists() else "x"
            )
            updater.os.utime(updater.OPENED, (t, t))

    def latest_release():
        asked.append(int(clock.now - START - start))
        if latest is None:
            raise OSError("offline")
        return latest, {}

    clock.sleep = sleep
    updater.time, updater.latest_release, updater._checked_at = clock, latest_release, 0.0
    updater.status.update(state="checking", latest=None, error=None)
    updater.status.pop("install", None)
    try:
        updater._loop()
    except End:
        pass
    finally:
        updater.time = updater_time
    return asked


def fresh():
    for f in (updater.OPENED, updater.LAST_CHECK):
        f.unlink(missing_ok=True)


def test_while_it_runs():
    fresh()
    assert run(0, 7 * 3600) == [5, 5 + 6 * 3600]
    fresh()
    assert run(0, 3 * 3600, opened=(3600, 3700, 3800)) == [5, 3600, 4200]


def test_new_proxy_each_time():
    fresh()
    assert run(0, 60) == [5]
    assert updater.status["state"] == "current"
    updater.OPENED.touch()
    assert run(120, 60) == [] and updater.status["state"] == "current" and updater.status["checked"]
    assert run(300, 600) == [305]
    assert run(5000, 60) == [5]
    updater.LAST_CHECK.write_text(json.dumps({"at": START + 6000, "latest": "99.0.0"}))
    assert run(6010, 60) == [5]


def test_odd():
    for text in ("", "[]", json.dumps({"at": "x", "latest": CURRENT}), json.dumps({"at": 9e99, "latest": CURRENT})):
        fresh()
        updater.LAST_CHECK.write_text(text)
        assert run(0, 60) == [5], text
    fresh()
    assert run(0, 1300, latest=None) == [5, 605, 1205] and not updater.LAST_CHECK.exists()
    updater._checked_at = updater_time.time() + 5000
    assert updater._due(updater._opened())


def test_program_data_dir():
    assert updater.paths.program_data_dir().name == "oncord"


if __name__ == "__main__":
    test_while_it_runs()
    test_new_proxy_each_time()
    test_odd()
    test_program_data_dir()
    print("update when opened ok")
