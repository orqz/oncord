# SPDX-License-Identifier: GPL-3.0-or-later
"""site/install.sh with --folder, and later runs that find the folder. See folder_tools.py."""

import os
import shlex
import shutil
import subprocess

from folder_tools import (
    MINE,
    ODD,
    REPO,
    app,
    apps,
    backend,
    bin_,
    clean_up,
    data,
    disk,
    home,
    install_folder,
    old_release,
    refused,
    release,
    site,
    tmp,
    tools,
    tree,
    update,
    works_in,
)

(tools / "curl").write_text(f"""#!/bin/sh
while [ $# -gt 0 ]; do
  case $1 in -o) out=$2; shift ;; https:*) file={shlex.quote(str(site))}/${{1##*/}} ;; esac
  shift
done
if [ -f "$file" ]; then cp "$file" "$out"; printf 200; else : >"$out"; printf 404; fi
""")
(tools / "curl").chmod(0o755)


def terminal(*args, ok=True, **more):
    env = dict(os.environ, PATH=f"{tools}:/usr/bin:/bin", **more)
    done = subprocess.run(
        ["bash", str(REPO / "site/install.sh"), *args], cwd=tmp, env=env, capture_output=True, text=True, timeout=120
    )
    assert ok is None or (done.returncode == 0) == ok, (done.stdout, done.stderr)
    return done.stdout + done.stderr


def test_terminal():
    release("2.0.0")
    odd = disk("terminal") / ODD
    odd.mkdir()
    dest = odd / "oncord"
    assert "needs a folder" in terminal("--folder", ok=False)
    assert "isn't there" in terminal("--folder", str(odd / "typo"), ok=False)
    assert not list(odd.iterdir()) and not app.exists() and not (bin_ / "oncord").exists()
    terminal("--folder", str(odd), "--no-inject")
    works_in(dest, "2.0.0")
    assert not (bin_ / "discord").exists()
    (dest / "notes.txt").write_text("mine")
    release("2.0.1")
    terminal()
    works_in(dest, "2.0.1")
    assert update(dest, "2.0.1") == "current"
    release("2.0.2")
    assert update(dest, "2.0.2") == "ready"
    works_in(dest, "2.0.2")

    broken = {"install.sh": 'case "$*" in *--prepared*) exit 1 ;; esac\n'}
    release("2.0.3", {**broken, install_folder.LIST: "VERSION\n"})
    assert "is back" in terminal(ok=False)
    works_in(dest, "2.0.2")
    release("2.0.3", broken)
    said = terminal(f"--folder={home}", ok=False)
    assert "Nothing changed" in said, said
    works_in(dest, "2.0.2")

    release("2.0.4")
    stamp = data / "proxy-stamp"
    proxy = subprocess.Popen(["bash", "-c", "read -r x", "--proxy-daemon"], stdin=subprocess.PIPE)
    stamp.write_text(f"{proxy.pid} x\n")
    assert "Discord is open" in terminal("--folder", str(data), ok=False)
    proxy.communicate(b"\n")
    terminal("--folder", str(data))
    works_in(app, "2.0.4")
    assert [p.name for p in dest.iterdir()] == ["notes.txt"]
    refused(odd, "something else")
    terminal()
    works_in(app, "2.0.4")

    away = disk("away")
    terminal("--folder", str(away))
    works_in(away / "oncord", "2.0.4")
    subprocess.run(["umount", str(away)], check=True)
    assert "isn't there now" in terminal(ok=False) and not list(away.iterdir())
    terminal("--folder", str(away))
    works_in(away / "oncord", "2.0.4")

    done = subprocess.run(["bash", str(REPO / "install.sh"), "--folder", str(away)], capture_output=True, text=True)
    assert done.returncode and "this copy stays in" in done.stderr
    old_release()
    before, new = (tree(away), tree(data)), disk("new")
    for args in ((), ("--folder", str(new))):
        assert "The newest normal version can't be in a folder of your choice yet." in terminal(*args, ok=False)
        assert (tree(away), tree(data)) == before and not list(new.iterdir())
    works_in(away / "oncord", "2.0.4")
    terminal("--folder", str(data))
    works_in(app, "0.2.8")
    assert not list(away.iterdir())
    terminal()
    works_in(app, "0.2.8")
    assert "can't be in a folder" in terminal("--folder", str(away), ok=False)
    works_in(app, "0.2.8")
    backend().uninstall()
    assert not data.exists()


def installed_in(folder):
    for path in (data, bin_, folder / "oncord", apps / "oncord.desktop"):
        subprocess.run(["rm", "-rf", str(path)], check=True)
    (apps / "discord.desktop").write_text(MINE)
    release("3.0.0")
    terminal("--folder", str(folder))
    dest = install_folder.current()
    works_in(dest, "3.0.0")
    if dest != app:
        (dest / "notes.txt").write_text("mine")
    return dest


def test_deleting_nothing_else():
    here, there = disk("here"), tmp / "there"
    dest = installed_in(here)
    there.mkdir()
    subprocess.run(["mount", "--bind", str(here), str(there)], check=True)
    terminal("--folder", str(there))
    works_in(dest, "3.0.0")
    assert (dest / "notes.txt").exists()
    subprocess.run(["umount", str(there)], check=True)

    (dest / install_folder.LIST).unlink()
    terminal()
    works_in(dest, "3.0.0")
    assert (dest / "notes.txt").exists() and "notes.txt" not in install_folder.listed(dest)

    photos = disk("photos")
    (photos / "photo.jpg").write_text("x")
    for folder in (here, data):
        dest = installed_in(folder)
        inside = dest / "photos"
        inside.mkdir()
        subprocess.run(["mount", "--bind", str(photos), str(inside)], check=True)
        before = tree(dest)
        for args in ((), ("--folder", str(there))):
            assert "is mounted in" in terminal(*args, ok=False)
            assert tree(dest) == before and (photos / "photo.jpg").exists() and not list(there.iterdir())
        subprocess.run(["umount", str(inside)], check=True)

    for folder, args in ((here, ()), (here, ("--folder", str(here))), (data, ())):
        dest = installed_in(folder)
        work = dest.with_name(dest.name + install_folder.WORK)
        work.mkdir()
        (dest / "notes.txt").write_text("mine")
        dest.rename(work / "old")
        shutil.copytree(work / "old", work / "oncord")
        if folder == data:  # the default folder's extra files are kept by the updater only
            install_folder.put_back(dest)
            assert (dest / "notes.txt").exists()
        terminal(*args)
        works_in(dest, "3.0.0")
        assert folder == data or (dest / "notes.txt").exists()

    away = disk("nogit")
    dest = installed_in(data)
    (dest / ".git").mkdir()
    before = tree(dest)
    assert "git checkout" in terminal(ok=False) and tree(dest) == before
    terminal("--folder", str(away))
    assert "git checkout" in terminal("--folder", str(data), ok=False)
    assert tree(dest) == before and install_folder.current() == away / "oncord"
    refused(data, "git checkout")


def test_killed_moves():
    """Killed before a command of site/install.sh, then run again without a choice."""
    first, second = disk("first"), disk("other")
    count, trap = tmp / "steps", tmp / "trap.sh"
    trap.write_text(f"""if [[ $0 == */site/install.sh ]]; then
  set -o functrace
  trap '(( ++steps == STOP )) && kill -9 $$; echo $steps >{shlex.quote(str(count))}' DEBUG
fi
""")
    for start, target in ((data, first), (first, second), (first, data)):
        dest = installed_in(start)
        terminal("--folder", str(target), BASH_ENV=str(trap), STOP="0")
        total = int(count.read_text(encoding="utf-8"))
        assert total > 60, total
        for stop in range(total - 75, total + 1, 9):
            shutil.rmtree(second / "oncord", ignore_errors=True)
            shutil.rmtree(first / "oncord", ignore_errors=True)
            dest = installed_in(start)
            terminal("--folder", str(target), ok=None, BASH_ENV=str(trap), STOP=str(stop))
            terminal()
            now = install_folder.current()
            works_in(now, "3.0.0")
            copies = [f for f in (app, first / "oncord", second / "oncord") if install_folder.whole(f)]
            assert copies == [now] and not install_folder.moving(), (start, target, stop, copies)
            assert start == data or (dest / "notes.txt").exists() or (now / "notes.txt").exists(), stop


if __name__ == "__main__":
    test_terminal()
    test_deleting_nothing_else()
    test_killed_moves()
    clean_up()
    print("install folder in the terminal ok")
