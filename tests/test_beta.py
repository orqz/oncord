# SPDX-License-Identifier: GPL-3.0-or-later
"""Betas: their numbers, texts and clean-up (tools/ci/beta.py), and how the updater gets one and goes back."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "tools" / "ci")]
import beta

import updater

tmp = Path(tempfile.mkdtemp(prefix="oncord-beta-test-"))


def stops(run, *args):
    """The message a step of the workflow fails with, or None."""
    try:
        run(*args)
    except SystemExit as e:
        return str(e)


def test_numbers():
    tags = ["v0.2.1", "v0.2.2", "v0.0.0-mac-test", "nightly"]
    assert beta.next_tag("0.2.3", tags) == "v0.2.3-beta.1"
    tags += ["v0.2.3-beta.2", "v0.2.3-beta.10", "v0.2.2-beta.40"]
    assert beta.next_tag("0.2.3", tags) == "v0.2.3-beta.11"
    assert beta.next_tag("0.2.10", tags) == "v0.2.10-beta.1"
    # nobody would be updated to these
    assert "v0.2.2 is out" in stops(beta.next_tag, "0.2.2", ["v0.2.2"])
    assert "v0.3.0-beta.1 is out" in stops(beta.next_tag, "0.2.3", [*tags, "v0.3.0-beta.1"])
    for odd in ("0.2.3-beta.1", "", "next"):
        assert "coming release" in stops(beta.next_tag, odd, tags)


def test_docs_and_text():
    assert beta.only_docs(["README.md", "docs/a.png", "site/index.html", "core/notes.md"]) and beta.only_docs([])
    assert not beta.only_docs(["docs/a.md", "core/updater.py"])
    text = beta.text(["fix <b>", "thanks @someone"], "v0.2.2")
    assert "v0.2.2 calls it" in text and "- fix &lt;b>\n" in text and "@someone" not in text
    assert "Get test versions" in text and "Get test versions" not in beta.text([], "v0.2.3")
    assert "OLD_NAME" not in text and "- and 5 more" in beta.text(["x"] * 105, "v0.2.3")


def test_from_git():
    """beta.py next, in a repo with a release, a beta and a docs change."""
    repo = tmp / "repo"
    repo.mkdir()
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    for who in ("AUTHOR", "COMMITTER"):
        env |= {f"GIT_{who}_NAME": "t", f"GIT_{who}_EMAIL": "t@example.com"}

    def git(*args):
        subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)

    def commit(file, text, title, tag=None):
        (repo / file).write_text(text)
        git("add", ".")
        git("commit", "-qm", title)
        if tag:
            git("tag", tag)

    git("init", "-q")
    commit("VERSION", "0.2.2\n", "v0.2.2", "v0.2.2")
    commit("VERSION", "0.2.3\n", "start 0.2.3")
    kept, beta.ROOT = beta.ROOT, repo
    try:
        version, text = beta.next_beta()
        assert version == "0.2.3-beta.1" and text.endswith("What's new\n\n- start 0.2.3\n"), text
        git("tag", "v0.2.3-beta.1")
        assert beta.next_beta() == ("", "")  # run again: nothing new
        commit("README.md", "hi", "docs")
        assert beta.next_beta() == ("", "")
        commit("a.py", "1", "fix it")
        version, text = beta.next_beta()
        assert version == "0.2.3-beta.2" and text.endswith("- fix it\n- docs\n- start 0.2.3\n"), text
        # as the workflow reads it
        os.environ["GITHUB_OUTPUT"] = str(tmp / "output")
        beta.main(["next"])
        lines = (tmp / "output").read_text(encoding="utf-8").splitlines()
        assert lines[0] == "version=0.2.3-beta.2" and lines[1] == "notes<<" + lines[-1]
    finally:
        beta.ROOT = kept


def test_clean_up():
    files = [{"name": "SHA256SUMS"}]

    def release(number, tag, draft=False, assets=files):
        return {"id": number, "tag_name": tag, "draft": draft, "assets": assets}

    new = release(9, "v0.2.3-beta.10")
    releases = [
        new,
        release(8, "v0.2.3-beta.10", draft=True),  # left by a stopped build
        release(7, "v0.2.3-beta.9"),
        release(6, "v0.2.2-beta.3"),
        release(5, "v0.2.4-beta.1"),  # newer
        release(4, "v0.2.2"),
        release(3, "v0.0.0-mac-test"),
        release(2, "v0.2.4", draft=True),
        release(1, "v0.2.3-beta"),
    ]
    tags = [r["tag_name"] for r in releases] + ["v0.2.3-beta.8", "very-old"]
    calls = []

    def gh(method, path):
        calls.append((method, path))
        if method == "GET":
            return releases if path.startswith("releases") else [{"ref": f"refs/tags/{t}"} for t in tags]

    beta.clean_up("v0.2.3-beta.10", gh)
    assert [path for method, path in calls if method == "DELETE"] == [
        "releases/8",
        "releases/7",
        "releases/6",
        "git/refs/tags/v0.2.3-beta.9",
        "git/refs/tags/v0.2.2-beta.3",
        "git/refs/tags/v0.2.3-beta.8",
    ]
    # nothing goes before the new one is out with its files, or for anything but a beta
    assert "isn't a beta" in stops(beta.old_betas, releases, tags, "v0.2.2")
    for not_out in ([], [release(9, "v0.2.3-beta.10", draft=True)], [release(9, "v0.2.3-beta.10", assets=[])]):
        assert "stay" in stops(beta.old_betas, [*not_out, *releases[2:]], tags, "v0.2.3-beta.10")


# the updater

DOWNLOAD = updater._download  # set_up() puts a fake in its place
switch = {"beta": False, "auto": True}
notes, installed = [], []
root = tmp / "app"
root.mkdir()
normal, newest = ("0.2.2", {}), ("0.2.3-beta.2", {})


def set_up(kind, version):
    (root / "VERSION").write_text(version)
    updater.ROOT = updater.BUNDLE = root
    updater.UPDATE_DIR = tmp / "update"
    updater.PENDING, updater.BLOCKED = updater.UPDATE_DIR / "pending.json", updater.UPDATE_DIR / "blocked.txt"
    shutil.rmtree(updater.UPDATE_DIR, ignore_errors=True)
    updater.install_kind = lambda: kind
    updater.clear_interrupted = lambda: None
    updater.status.update(state="checking", latest=None, error=None)
    updater.hooks.update(
        test_versions=lambda: switch["beta"],
        enabled=lambda: switch["auto"],
        notify=lambda text, *button: notes.append(text),
        log=None,
    )
    files = {name: name for name in updater.asset_names(kind)} if kind in updater.ASSETS else {}
    updater.latest_release = lambda: ((newest if switch["beta"] else normal)[0], files)
    updater.published_sha256 = lambda *_a: None
    updater._download = lambda url, dest, sha256=None: dest.write_bytes(b"MZ")
    updater.apply_linux = lambda url, version, sha256=None: (
        installed.append(version),
        (root / "VERSION").write_text(version),
    )
    switch.update(beta=False, auto=True)
    notes.clear()
    installed.clear()


def click(on):
    switch["beta"] = on
    updater.test_versions_changed(on)


def test_switch():
    for kind in ("linux", "macos"):
        set_up(kind, "0.2.2")
        click(True)
        assert "could break or not start" in notes[0] and installed == ["0.2.3-beta.2"], kind
        assert updater.status["state"] == "ready" and "v0.2.3-beta.2 is installed" in notes[1]
        # off, even without automatic updates: the normal version again, once
        switch["auto"] = False
        click(False)
        assert installed[1:] == ["0.2.2"] and updater.status["state"] == "ready"
        assert "v0.2.2 is ready" in updater.about_lines()[1]
        updater.check_once()
        assert installed[1:] == ["0.2.2"] and updater.status["state"] == "current"
    # a normal version never goes back, and a checkout is never changed
    set_up("linux", "0.2.4")
    updater.check_once()
    assert not installed and updater.status["state"] == "current"
    set_up("git", "0.2.3-beta.1")
    click(True)
    click(False)
    assert (
        not installed
        and not updater.PENDING.exists()
        and (root / "VERSION").read_text(encoding="utf-8") == "0.2.3-beta.1"
    )


def test_switch_windows():
    waiting = lambda: (updater.pending_windows_update() or Path("none")).name  # noqa: E731
    set_up("windows", "0.2.2")
    click(True)
    assert waiting() == "oncord-setup-0.2.3-beta.2.exe"
    click(False)  # changed their mind before the restart
    assert waiting() == "none" and updater.status["state"] == "current"
    set_up("windows", "0.2.3-beta.1")
    click(False)
    assert waiting() == "oncord-setup-0.2.2.exe"
    click(True)  # and again: the normal version doesn't come, the newest beta does
    assert waiting() == "oncord-setup-0.2.3-beta.2.exe"
    assert len(list(updater.UPDATE_DIR.glob("*.exe"))) == 1  # old setups don't pile up
    click(False)
    ran = []
    popen, updater.subprocess.Popen = updater.subprocess.Popen, lambda cmd, **_kw: ran.append(Path(cmd[0]).name)
    try:
        assert updater.start_pending(["/S"]) and ran == ["oncord-setup-0.2.2.exe"]
    finally:
        updater.subprocess.Popen = popen
    updater.PENDING.write_text(json.dumps({"version": "0.2.2", "installer": str(root), "back": True}))
    (root / "VERSION").write_text("0.2.2")  # it is installed: not again
    assert waiting() == "none"


def test_deleted_beta():
    """It goes away while it is downloaded: the next one comes, or nothing changes."""
    for by_list in (False, True):
        set_up("linux", "0.2.2")
        switch["beta"] = True
        files = {"oncord-update-linux.tar.gz": "x"}
        answers = [("0.2.3-beta.2", files), ("0.2.3-beta.3", files)]
        updater.latest_release = lambda: answers.pop(0) if len(answers) > 1 else answers[0]
        fake_install, gone = updater.apply_linux, {"0.2.3-beta.2"}

        def missing(version):
            if version in gone:
                raise urllib.error.HTTPError("u", 404, "gone", {}, None)

        def no_list(_assets, _name, version):
            try:
                missing(version)
            except urllib.error.HTTPError as e:
                raise updater.BadDownload("no list") from e

        if by_list:
            updater.published_sha256 = no_list
        else:
            updater.apply_linux = lambda url, version, sha256=None: (missing(version), fake_install(url, version))
        updater.check_once()
        assert installed == ["0.2.3-beta.3"] and updater.status["state"] == "ready"
        (root / "VERSION").write_text("0.2.2")
        installed.clear()
        gone.add("0.2.3-beta.3")
        updater.status["state"] = "checking"
        updater.check_once()
        assert not installed and updater.status["error"] == "The update to v0.2.3-beta.3 didn't work"


def test_half_a_download():
    class Cut:
        headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            pass

        def read(self, _n):
            raise OSError("cut off")

    kept, updater._get = updater._get, lambda url, timeout=15: Cut()
    folder = tmp / "half"
    folder.mkdir()
    try:
        DOWNLOAD("u", folder / "a.exe")
        raise SystemExit("half a file counted as a download")
    except OSError:
        assert not any(folder.iterdir())
    updater._get = kept


if __name__ == "__main__":
    test_numbers()
    test_docs_and_text()
    test_from_git()
    test_clean_up()
    test_switch()
    test_switch_windows()
    test_deleted_beta()
    test_half_a_download()
    shutil.rmtree(tmp, ignore_errors=True)
    print("beta tests passed")
