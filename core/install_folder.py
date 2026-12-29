# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux: the folder oncord is in, <oncord data>/app or one the user chose. The logs, the proxy's key and the shortcuts'
backups stay in <oncord data>. LIST names what oncord put into a chosen folder: nothing else there is ever deleted.
Standard library only: the installer, install.sh and site/install.sh use it."""

import contextlib
import errno
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import discord_installs
import launcher

NAME = "oncord"  # a chosen folder always gets one of its own in it
LIST = ".oncord-files"
WORK = ".oncord-update"  # beside the install, see core/updater.py
NEEDED = 400 << 20  # bytes: a release takes about half of that
# all that a Linux release ever had at its top, and what setting it up adds
RELEASE = {".venv", "LICENSE", "README.md", "VERSION", "assets", "core", "install.sh", "launchers", "oncord", "plugins"}
RELEASE |= {"preload", "python", "requirements.txt", LIST}
NOT_YET = "The newest normal version can't be in a folder of your choice yet."


class Refused(Exception):
    """Nothing was changed. The text says why."""


def default():
    return launcher.data_dir() / "app"


def _record():
    return launcher.data_dir() / "install-folder"


def same(one, other):
    """Also when a disk is mounted at two places."""
    try:
        return os.path.samefile(one, other)
    except OSError:  # one of them isn't there
        return os.path.realpath(one) == os.path.realpath(other)


def is_default(folder):
    return same(folder, default())


def within(folder, other):
    return any(same(f, other) for f in (folder, *folder.parents))


def listed(folder):
    """The names oncord put there."""
    try:
        names = (folder / LIST).read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return set()
    return {n for n in names if n not in ("", ".", "..") and "/" not in n} if "VERSION" in names else set()


def ours(folder):
    """Was it made by an install in a chosen folder?"""
    return not folder.is_symlink() and bool(listed(folder)) and not (folder / ".git").exists()


def whole(folder):
    """A complete oncord, but not a git checkout."""
    needs = ("VERSION", "install.sh", "oncord", "core/launcher.py")
    return all((folder / name).is_file() for name in needs) and not (folder / ".git").exists()


def _possible(folder):
    """Would place() give it? A damaged note must not lead anywhere else."""
    return folder.is_absolute() and (folder.name == NAME or is_default(folder))


def recorded():
    try:
        folder = Path(_record().read_text(encoding="utf-8").rstrip("\n"))
    except (OSError, ValueError):
        return None
    return folder if _possible(folder) else None


def record(folder):
    if is_default(folder):
        _record().unlink(missing_ok=True)
        return
    _record().parent.mkdir(parents=True, exist_ok=True)
    new = _record().with_name(_record().name + ".new")
    new.write_text(f"{folder}\n", encoding="utf-8")
    new.replace(_record())


def current():
    """Where oncord is, or would go when nobody chooses."""
    link = launcher._bin_dir() / "oncord"
    linked = Path(os.path.realpath(link)).parent if link.is_symlink() else None
    if linked and is_default(linked) and (default() / "VERSION").exists():
        return default()
    if linked and ours(linked):
        return linked
    return recorded() or default()


def chosen(folder):
    """Is that the folder the user chose, also if LIST is gone?"""
    return ours(folder) or (recorded() is not None and same(folder, recorded()) and not is_default(folder))


def unlisted(folder):
    """The user's choice, but LIST is gone or damaged."""
    return chosen(folder) and not ours(folder) and whole(folder)


def missing():
    """What to say when the chosen folder is gone, or None."""
    folder = current()
    if is_default(folder) or ours(folder) or unlisted(folder) or (_work(folder) / "old").is_dir():
        return None
    if folder.is_dir() and any(folder.iterdir()):
        return f"The oncord in {folder} is damaged, and so is its list of files. Choose another folder."
    return f"oncord is in {folder}, but that folder isn't there now. Connect its disk, or choose a folder again."


def place(chosen):
    """The folder oncord gets when the user chose this one."""
    folder = Path(os.path.realpath(os.path.expanduser(chosen)))
    data = Path(os.path.realpath(launcher.data_dir()))
    if folder in (data, data.parent) or is_default(folder):
        return default()
    # an update can't swap a disk's own folder
    while folder.name != NAME or folder == Path(os.path.realpath(Path.home())) or os.path.ismount(folder):
        folder /= NAME
    return folder


def _work(folder):
    return folder.with_name(folder.name + WORK)


def _mounts():
    """Where disks and folders are mounted. A folder of the same disk counts too, and os.path.ismount misses that."""
    if not sys.platform.startswith("linux"):
        return []
    try:
        lines = Path("/proc/self/mountinfo").read_bytes().splitlines()
    except OSError as e:
        raise Refused("oncord can't see which disks are mounted, so it changed nothing.") from e
    plain = lambda name: re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), name)  # noqa: E731
    return [Path(os.fsdecode(plain(line.split()[4]))) for line in lines]


def ready(folder):
    """An update copies the folder and deletes the old one, with all that is mounted in it."""
    here, work = Path(os.path.realpath(folder)), Path(os.path.realpath(_work(folder)))
    for point in _mounts():
        if here in point.parents or work in (point, *point.parents):
            raise Refused(f"Something is mounted in {point}, inside oncord's folder. Unmount it, then try again.")


def put_back(folder):
    """Where two folders can't change places in one step, an update that was cut short can leave the only copy
    beside."""
    old = _work(folder) / "old"
    if old.is_dir() and not old.is_symlink() and not os.path.lexists(folder):
        old.rename(folder)


def clear(folder):
    """Removes what an update leaves beside the folder."""
    put_back(folder)
    work = _work(folder)
    if os.path.lexists(work) and not work.is_symlink():
        ready(folder)
        shutil.rmtree(work, ignore_errors=True)


def _not_git(folder):
    if is_default(folder) and (folder / ".git").exists():
        raise Refused(f"The oncord in {folder} is a git checkout, so it stays as it is. Update it with: oncord update")


def choose(chosen):
    folder = place(chosen)
    if same(folder, current()):
        folder = current()  # by its other path nothing would move
    else:
        _not_git(folder)
    if any(c == "\\" or not c.isprintable() for c in str(folder)):
        raise Refused("This folder's name has a character that shortcuts can't hold. Choose another folder.")
    if not is_default(folder):
        check(folder)
    return folder


def _reserved():
    home = Path.home()
    return (
        launcher.data_dir(),
        home / ".local/share/oncord",  # the logs, see core/paths.py
        Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "oncord",
        Path(os.environ.get("XDG_CACHE_HOME") or home / ".cache") / "oncord",
    )


def check(folder):
    """Can oncord be installed and updated in it?"""
    parent, now = folder.parent, current()
    for other in _reserved():
        if within(folder, other):
            raise Refused(f"oncord keeps its own data in {other}. Choose another folder.")
    if not same(folder, now) and (within(folder, now) or within(now, folder)):
        raise Refused(f"{folder} and the oncord you have now are inside each other. Choose another folder.")
    ready(folder)
    try:
        if not parent.is_dir():
            raise Refused(f"{parent} isn't there. Make that folder first, or choose another one.")
        if folder.is_symlink():
            raise Refused(f"{folder} is a link. Choose the folder it leads to, or another one.")
        if (
            folder.exists()
            and not ours(folder)
            and not unlisted(folder)
            and not (folder.is_dir() and not any(folder.iterdir()))
        ):
            raise Refused(f"There is already something else in {folder}. Choose another folder.")
        work = _work(folder)
        if os.path.lexists(work) and not _is_work(work):
            raise Refused(f"{work} is in the way. Move it, or choose another folder.")
    except PermissionError as e:
        raise Refused(f"You can't open {parent}. Choose a folder that's yours.") from e
    if folder.exists() and not os.access(folder, os.W_OK | os.X_OK):
        raise Refused(f"You can't change {folder}. Choose a folder that's yours.")
    _try(parent, _work(folder))
    if os.statvfs(parent).f_flag & os.ST_NOEXEC:
        raise Refused(f"Programs can't run from the disk that {parent} is on. Choose another folder.")
    if shutil.disk_usage(parent).free < NEEDED:
        raise Refused(f"The disk that {parent} is on is too full. oncord needs {NEEDED >> 20} MB there.")


def _is_work(work):
    """What an install that was cut short left?"""
    return (
        work.is_dir()
        and not work.is_symlink()
        and all(p.name in ("old", "venv") or p.name.startswith("oncord") for p in work.iterdir())
    )


def _try(parent, work):
    """An update makes this folder there, with links and programs in it."""
    new = not work.exists()
    try:
        work.mkdir(exist_ok=True)
        there = Path(tempfile.mkdtemp(prefix="oncord-try-", dir=work))
    except OSError as e:
        if e.errno in (errno.ENOSPC, errno.EDQUOT):
            raise Refused(f"The disk that {parent} is on is full.") from e
        raise Refused(f"You can't write in {parent}. Choose a folder that's yours.") from e
    try:
        file = there / "file"
        file.touch()
        file.chmod(0o700)
        (there / "link").symlink_to("file")
        works = file.stat().st_mode & 0o777 == 0o700
    except OSError:
        works = False
    finally:
        shutil.rmtree(there, ignore_errors=True)
        if new:
            with contextlib.suppress(OSError):
                work.rmdir()
    if not works:
        raise Refused(f"The disk that {parent} is on isn't formatted for Linux programs. Choose another folder.")


def relist(folder):
    """LIST again, from what a release has. Anything else counts as the user's."""
    if unlisted(folder):
        new = folder / (LIST + ".new")
        new.write_text("".join(f"{name}\n" for name in sorted(RELEASE)), encoding="utf-8")
        new.replace(folder / LIST)


def carry(folder, new):
    """`new` is about to replace this folder: it gets the user's own files from there, and in a chosen one LIST."""
    if is_default(folder):
        if folder.is_dir() and not (folder / "VERSION").exists():  # kept there by _remove_default()
            _copy(folder, sorted(set(os.listdir(folder)) - RELEASE), new)
        return
    before = listed(folder)  # the updater copies what only older releases had, so that stays listed
    made = {*os.listdir(new), *before, LIST}
    (new / LIST).write_text("".join(f"{name}\n" for name in sorted(made)), encoding="utf-8")
    if folder.is_dir():
        _copy(folder, sorted(set(os.listdir(folder)) - before), new)


def _copy(folder, names, new):
    for name in names:
        to = new / name
        while os.path.lexists(to):  # the new version has a file of that name
            to = to.with_name(to.name + ".yours")
        subprocess.run(["cp", "-a", "--", str(folder / name), str(to)], check=True)


def _delete(path):
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def remove(folder, log, last=False):
    """last: the oncord people have goes too, because they uninstall it."""
    if not last and same(folder, current()):
        raise Refused(f"{folder} is where oncord is now, so it stays.")
    try:
        ready(folder)
        if is_default(folder):
            _remove_default(log)
        elif ours(folder):
            _remove_chosen(folder, log)
        elif folder.is_dir() and not whole(folder):  # oncord's files went before
            if any(folder.iterdir()):
                log(f"kept what else is in {folder}")
        elif folder.is_dir():
            log(f"kept {folder}: its list of oncord's files is gone. Look in it, then delete it yourself")
        else:
            log(f"{folder} isn't there now, so oncord's files in it stay. Delete them when its disk is back.")
    except OSError as e:
        raise Refused(f"Couldn't remove {e.filename or folder}: {e.strerror}") from e


def _remove_default(log):
    """After a move. What no release had is the user's."""
    app = default()
    if app.is_symlink():
        log(f"removed the link {app}, the folder it leads to stays")
        app.unlink()
    elif app.is_dir() and not (app / ".git").exists():
        _empty(app, RELEASE, log)
    clear(app)


def _remove_chosen(folder, log):
    if _is_work(_work(folder)):
        clear(folder)
    _empty(folder, listed(folder), log)


def _empty(folder, names, log):
    for name in sorted(names - {LIST}):
        _delete(folder / name)
    (folder / LIST).unlink(missing_ok=True)
    if any(folder.iterdir()):
        log(f"removed oncord from {folder}, and kept what else is in it")
        return
    with contextlib.suppress(OSError):  # an empty one may stay
        folder.rmdir()
    log(f"removed {folder}")


def _move():
    return launcher.data_dir() / "install-moving"


def moving():
    """(from, to) of a move that isn't finished, or None."""
    try:
        folders = [Path(line) for line in _move().read_text(encoding="utf-8").splitlines()]
    except (OSError, ValueError):
        return None
    return tuple(folders) if len(folders) == 2 and all(map(_possible, folders)) else None


def begin(old, new):
    """Before a move changes anything, so that finish() can go on after a cut."""
    if not same(old, new):
        note = _move().with_name(_move().name + ".new")
        note.write_text(f"{old}\n{new}\n", encoding="utf-8")
        note.replace(_move())


def end():
    _move().unlink(missing_ok=True)


def _connect(folder):
    """The shortcuts and the `discord` command open the oncord there. A cut can have left them at the other one."""
    script = str(folder / "install.sh")
    done = subprocess.run(
        ["bash", script, "--update", "--prepared"], cwd=folder, stdin=subprocess.DEVNULL, capture_output=True
    )
    if done.returncode:
        raise Refused(f"The shortcuts couldn't be changed to open {folder}, so both copies stay for now.")


def finish(log):
    """One of the two folders is the one oncord opens from. The other goes, but only if this one is complete."""
    folders = moving()
    if not folders:
        return
    for folder in folders:
        put_back(folder)
    now = current()
    if not whole(now):  # cut before the shortcuts changed
        now = next((f for f in reversed(folders) if whole(f) and (is_default(f) or ours(f))), None)
    if now:
        record(now)
        if not same(now, current()):  # the shortcuts open another one
            now = None
    if now:
        _connect(now)
    for folder in folders:
        if now and same(folder, now):
            if _is_work(_work(folder)):
                clear(folder)
        elif now and (os.path.lexists(folder) or not folder.parent.is_dir()):
            remove(folder, log)
            _follow(folder, now, log)
        elif not os.path.lexists(folder) and _is_work(_work(folder)):
            clear(folder)
    if not now and all(os.path.lexists(f) for f in folders):
        log(
            f"a move was cut short, and it isn't clear which oncord is the right one: kept {folders[0]} and {folders[1]}"
        )
    end()


def _follow(old, now, log):
    """Copies of oncord's entries that open it when the PC starts."""
    entries = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart"
    script = lambda folder: launcher._desktop_quote(str(folder / "oncord"))  # noqa: E731
    discord = discord_installs.recorded(launcher.manifest_path()) or launcher.STABLE
    wrapper = launcher._bin_dir() / discord.command
    direct = is_default(now) or not launcher._is_ours_file(wrapper)
    opens = f"{script(now)} --discord" if direct else launcher._desktop_quote(str(wrapper))
    changes = ((f"Exec={script(old)} --discord", f"Exec={opens}"), (f"Exec={script(old)}", f"Exec={script(now)}"))
    for entry in entries.glob("*.desktop"):
        try:
            if entry.is_symlink():
                continue
            before = entry.read_text(encoding="utf-8").split("\n")
            after = []
            for line in before:
                for was, is_now in changes:
                    if line == was or line.startswith(was + " "):
                        line = is_now + line[len(was) :]
                        break
                if line.startswith(f"Icon={old}/"):
                    line = f"Icon={now}/" + line[len(f"Icon={old}/") :]
                after.append(line)
            if after != before:
                new = entry.with_name(entry.name + ".oncord-tmp")
                new.write_text("\n".join(after), encoding="utf-8")
                shutil.copymode(entry, new)
                new.replace(entry)
        except (OSError, ValueError) as e:
            log(f"couldn't change {entry}: {e}")


def _proxy_runs():
    try:
        pid = (launcher.data_dir() / "proxy-stamp").read_text(encoding="utf-8").split()[0]
        return pid.isdigit() and b"--proxy-daemon" in Path("/proc", pid, "cmdline").read_bytes()
    except (OSError, ValueError, IndexError):
        return False


def where(chosen, able=True):
    """For site/install.sh. Nothing chosen: the folder of before. able: does the new release know this file?"""
    now = current()
    ready(now)
    folder = choose(chosen) if chosen else now
    _not_git(folder)
    if not able and not is_default(folder):
        raise Refused(f"{NOT_YET} Nothing was changed.")
    if not chosen and not is_default(now):
        if gone := missing():
            raise Refused(gone)
        check(now)
    if not same(folder, now) and (now / "VERSION").exists() and _proxy_runs():
        raise Refused("Discord is open. Quit it (tray icon, Quit Discord), wait half a minute and try again.")
    return folder


def main(command, *args):
    folders = [Path(a) for a in args]
    log = lambda text: print("oncord:", text)  # noqa: E731
    try:
        if command == "current":
            print(current())
        elif command == "where":
            print(where(args[0], args[1] == "able"))
        elif command == "finish":
            finish(log)
        else:
            {"carry": carry, "record": record, "relist": relist, "begin": begin, "end": end, "clear": clear}[command](
                *folders
            )
    except Refused as e:
        print("oncord:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
