# SPDX-License-Identifier: GPL-3.0-or-later
"""Updates on Linux (core/updater.py and site/install.sh): a download that isn't the published file is
refused, and whatever goes wrong, a whole oncord is left. Killed before every step, in temporary folders."""

import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if not sys.platform.startswith("linux"):
    print("skip: updates in place are tested on Linux")
    sys.exit(0)

tmp = Path(tempfile.mkdtemp(prefix="oncord-swap-"))
home, site, bin_ = tmp / "home", tmp / "site", tmp / "bin"
app = home / ".local/share/oncord/app"
settings = home / ".config/oncord/settings.json"
for folder in (site, bin_, app.parent, settings.parent):
    folder.mkdir(parents=True)
settings.write_text('{"mine": 1}')
ASSET = "oncord-update-linux.tar.gz"
ENV = {"PATH": f"{bin_}:/usr/bin:/bin", "HOME": str(home), "PIP_NO_INDEX": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}

# "GitHub"
(bin_ / "curl").write_text(f"""#!/bin/sh
while [ $# -gt 0 ]; do
  case $1 in -o) out=$2; shift ;; -w) code=1; shift ;; -f*) fail=1 ;; https:*) file={site}/${{1##*/}} ;; esac
  shift
done
if [ -f "$file" ]; then cp "$file" "$out"; answer=200; else : > "$out"; answer=404; fi
[ -z "$code" ] || printf $answer
[ -z "$fail" ] || [ $answer = 200 ]
""")
(bin_ / "curl").chmod(0o755)

# a stub of the release's install.sh, quick enough to run a hundred times; FAIL names the step that goes wrong
STUB = """set -e
cd "$(dirname "$0")"
echo "$*" >> "$HOME/runs"
case "$*" in
  *--prepare\\ *) [ -z "$SLOW" ] || { sleep 2; echo "$SLOW" >> "$HOME/slow"; }; cp -a "$2/.venv" .venv; echo new > .venv/packages; [ "$FAIL" != prepare ] ;;
  *) [ "$FAIL" != links ] ;;
esac
"""


def release(install_sh=STUB, prepare=True, sums=True, extra=None, version="0.2.0"):
    """Publishes a version on the fake GitHub."""
    src = tmp / "src" / "oncord"
    shutil.rmtree(src.parent, ignore_errors=True)
    for name, text in {
        "VERSION": f"{version}\n",
        "oncord": "#!/bin/sh\necho new\n",
        "install.sh": install_sh,
        "core/code.py": "NEW = 1\n",
        "launchers/environment.sh": "--prepare)" if prepare else "",
        **(extra or {}),
    }.items():
        (src / name).parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            (src / name).write_bytes(text)
        else:
            (src / name).write_text(text)
    for old in site.iterdir():
        old.unlink()
    with tarfile.open(site / ASSET, "w:gz") as t:
        t.add(src, "oncord")
    if sums:
        digest = hashlib.sha256((site / ASSET).read_bytes()).hexdigest()
        (site / "SHA256SUMS").write_text(f"{'0' * 64}  oncord-setup.exe\n{digest}  {ASSET}\n")


def old_install():
    """Version 0.1.0 is installed, with a file of the user's own beside it."""
    shutil.rmtree(app.parent, ignore_errors=True)
    for name, text in {
        "VERSION": "0.1.0\n",
        "oncord": "#!/bin/sh\necho old\n",
        "core/code.py": "OLD = 1\n",
        "core/gone.py": "",
        ".venv/packages": "old\n",
        "notes.txt": "mine",
    }.items():
        (app / name).parent.mkdir(parents=True, exist_ok=True)
        (app / name).write_text(text)


def files(folder):
    return {str(p.relative_to(folder)): p.read_text(encoding="utf-8") for p in sorted(folder.rglob("*")) if p.is_file()}


def installed():
    """Which version is there. Fails if it is a mix of two, or lost the settings."""
    found = files(app)
    found.pop("notes.txt", None)
    version = found["VERSION"].strip()
    old = {
        "VERSION": "0.1.0\n",
        "oncord": "#!/bin/sh\necho old\n",
        "core/code.py": "OLD = 1\n",
        "core/gone.py": "",
        ".venv/packages": "old\n",
    }
    new = {**files(tmp / "src" / "oncord"), ".venv/packages": "new\n"}
    assert found == (old if version == "0.1.0" else new), (version, sorted(found))
    assert settings.read_text(encoding="utf-8") == '{"mine": 1}'
    return version


UPDATER = """
import json, os, signal, sys
sys.path.insert(0, sys.argv[1])
import updater
from pathlib import Path
updater.ROOT = updater.BUNDLE = Path(sys.argv[2])
updater.install_kind = lambda: "linux"
site, stop = Path(sys.argv[3]), int(sys.argv[4])
version = sys.argv[5]
updater.latest_release = lambda: (version, {f.name: f.as_uri() for f in site.iterdir()})
steps = 0
CHANGES = ("os.", "shutil.", "subprocess.Popen", "ctypes.dlsym")
def step(event, args):
    global steps
    if event.startswith(CHANGES) and event not in ("os.listdir", "os.scandir", "os.walk") or (
        event == "open" and isinstance(args[1], str) and "w" in args[1]
    ):
        steps += 1
        if steps == stop:
            os.kill(os.getpid(), signal.SIGKILL)
sys.addaudithook(step)
updater.check_once()
print(json.dumps([updater.status["state"], updater.status["error"], steps]))
"""


def updater_command(stop=0, version="0.2.0"):
    return [sys.executable, "-c", UPDATER, str(REPO / "core"), str(app), str(site), str(stop), version]


def update(stop=0, version="0.2.0", **env):
    """core/updater.py in a process of its own -> (state, error, steps), None if it was killed."""
    r = subprocess.run(
        updater_command(stop, version),
        cwd=tmp,
        env={**ENV, **env},
        capture_output=True,
        text=True,
        timeout=60,
    )
    if stop and r.returncode == -9:
        return None
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def one_line(*args, **env):
    return subprocess.run(
        ["bash", str(REPO / "site/install.sh"), *args],
        cwd=tmp,
        env={**ENV, **env},
        capture_output=True,
        text=True,
        timeout=120,
    )


def leftovers():
    return [p.name for p in app.parent.iterdir() if p.name not in ("app", "update", "update.lock", "launcher-chosen")]


# the updater

release()
old_install()
held = open(app / "core/code.py")  # a running oncord
state, error, steps = update()
assert (state, error, installed()) == ("ready", None, "0.2.0") and not leftovers()
assert (app / "notes.txt").read_text(encoding="utf-8") == "mine" and held.read() == "OLD = 1\n"
runs = (home / "runs").read_text(encoding="utf-8").splitlines()
assert runs == [f"--prepare {app}", "--update --prepared"], runs

for step in ("prepare", "links"):
    old_install()
    state, error, _ = update(FAIL=step)
    assert (state, installed()) == ("error", "0.1.0") and "didn't work" in error and not leftovers(), (step, error)

(site / ASSET).write_bytes((site / ASSET).read_bytes() + b"x")
(home / "runs").unlink()
state, error, _ = update()
assert (state, installed()) == ("error", "0.1.0") and "isn't the file" in error and not leftovers(), error
assert not (home / "runs").exists()  # nothing of it ran

release()
(site / "SHA256SUMS").write_text(f"{'0' * 64}  something-else\n")
assert update()[0] == "error" and installed() == "0.1.0"
release(sums=False)  # v0.2.1 and older
assert update()[0] == "ready" and installed() == "0.2.0"

old_install()
release(sums=False, version="0.2.2")
assert update(version="0.2.2")[0] == "error" and installed() == "0.1.0"
r = one_line()
assert r.returncode and "has no SHA256SUMS" in r.stderr and installed() == "0.1.0" and not leftovers(), r.stderr

release()
seen = set()
assert steps > 15, steps
for stop in range(1, steps + 1):
    old_install()
    assert update(stop) is None, stop
    seen.add(installed())
    update()
    assert installed() == "0.2.0" and not leftovers(), stop
assert seen == {"0.1.0", "0.2.0"}, seen

# the proxy ends while its update is being set up: that goes on without it, and the next one waits
old_install()
(home / "runs").unlink()
cut_short = subprocess.Popen(updater_command(), cwd=tmp, env={**ENV, "SLOW": "first"}, stdout=subprocess.DEVNULL)
while not (home / "runs").exists():
    time.sleep(0.01)
cut_short.kill()
cut_short.wait()
assert installed() == "0.1.0" and not (home / "slow").exists()
assert update()[0] == "ready" and (home / "slow").exists()
assert installed() == "0.2.0" and not leftovers()

# the one-line install

old_install()
(home / "runs").unlink()
r = one_line("--no-inject")
assert r.returncode == 0 and installed() == "0.2.0" and not leftovers(), r.stderr
runs = (home / "runs").read_text(encoding="utf-8").splitlines()
assert runs == [f"--prepare {app}", "--prepared --no-inject"], runs

# it leaves the betas
for before, after in (
    ('{"a": "é", "test_versions": true}', {"a": "é", "test_versions": False}),
    ('{"a": 1}', {"a": 1}),
):
    settings.write_text(before, encoding="utf-8")
    old_install()
    assert one_line().returncode == 0 and json.loads(settings.read_bytes()) == after
settings.write_text("{broken")
old_install()
r = one_line()
assert r.returncode == 0 and settings.read_text(encoding="utf-8") == "{broken", r.stderr
settings.write_text('{"mine": 1}')

for step in ("prepare", "links"):
    old_install()
    r = one_line(FAIL=step)
    assert r.returncode and installed() == "0.1.0" and not leftovers(), (step, r.stderr)

(site / ASSET).write_bytes((site / ASSET).read_bytes() + b"x")
r = one_line()
assert r.returncode and "SHA256SUMS" in r.stderr and installed() == "0.1.0" and not leftovers(), r.stderr

release(
    prepare=False,
    sums=False,
    install_sh='cd "$(dirname "$0")"; mkdir -p .venv; echo new > .venv/packages; [ "$FAIL" != links ]\n',
)
r = one_line(FAIL="links")  # v0.2.1 and older
assert r.returncode and installed() == "0.1.0", r.stderr
r = one_line()
assert r.returncode == 0 and "wasn't checked" in r.stdout and installed() == "0.2.0", r.stderr

# killed before every command of the script
release()
trap = tmp / "trap.sh"
trap.write_text("""if [[ $0 == */site/install.sh ]]; then
  set -o functrace
  trap '(( ++steps == STOP )) && kill -9 $$; echo $steps > "$HOME/steps"' DEBUG
fi
""")
old_install()
r = one_line(BASH_ENV=str(trap), STOP="0")
assert r.returncode == 0, r.stderr
steps, seen = int((home / "steps").read_text(encoding="utf-8")), set()
assert steps > 30, steps
for stop in range(1, steps + 1):
    old_install()
    r = one_line(BASH_ENV=str(trap), STOP=str(stop))
    if r.returncode != -9:  # the last ones, when it is done
        assert r.returncode == 0, (stop, r.stderr)
    seen.add(installed())
    if stop % 5 == 0:
        assert one_line().returncode == 0 and installed() == "0.2.0" and not leftovers(), stop
assert seen == {"0.1.0", "0.2.0"}, seen

# where one step can't exchange two folders

sys.path.insert(0, str(REPO / "core"))
import ctypes

import updater

old_install()
new = app.parent / "new"
shutil.copytree(tmp / "src" / "oncord", new)
real, ctypes.CDLL = ctypes.CDLL, lambda *_a, **_kw: object()
try:
    updater.swap(app, new, app.parent / "spare")
finally:
    ctypes.CDLL = real
assert (app / "VERSION").read_text(encoding="utf-8") == "0.2.0\n" and (new / "VERSION").read_text(
    encoding="utf-8"
) == "0.1.0\n"
assert leftovers() == ["new"]

# the real install.sh: .venv is copied, and its programs run the final folder's Python

wheel = tmp / "demo-1.0-py3-none-any.whl"
with zipfile.ZipFile(wheel, "w") as z:
    z.writestr("demo.py", "import sys\n\ndef main():\n    print(sys.prefix)\n")
    z.writestr("demo-1.0.dist-info/METADATA", "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n")
    z.writestr("demo-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
    z.writestr("demo-1.0.dist-info/entry_points.txt", "[console_scripts]\ndemo = demo:main\n")
    z.writestr("demo-1.0.dist-info/RECORD", "")
release(
    install_sh=(REPO / "install.sh").read_text(encoding="utf-8"),
    extra={
        "launchers/environment.sh": (REPO / "launchers/environment.sh").read_text(encoding="utf-8"),
        "requirements.txt": "./demo-1.0-py3-none-any.whl\n",
        wheel.name: wheel.read_bytes(),
        "preload/Makefile": "lib:\n\ttouch $@\n",
        "core/launcher.py": "",
        "assets/icon-256.png": "",
    },
)
shutil.rmtree(app.parent)
r = one_line("--no-inject")
assert r.returncode == 0, r.stderr + r.stdout
venv = app / ".venv"
prefix = lambda: subprocess.run([venv / "bin/demo"], capture_output=True, text=True).stdout.strip()  # noqa: E731
assert prefix() == str(venv) and (app / "preload/lib").exists()
assert (home / ".local/bin/oncord").resolve() == app / "oncord"
kept = venv / "kept"
kept.write_text("")
(app / "VERSION").write_text("0.1.0\n")
shutil.rmtree(app / "preload")
assert update()[0] == "ready" and prefix() == str(venv) and kept.exists() and (app / "preload/lib").exists()
assert not [f for f in (venv / "bin").iterdir() if f.is_file() and b"oncord-update" in f.read_bytes()]

# the old one's packages stay as they were while the new one is prepared
programs = lambda: {p.name: p.read_bytes() for p in (venv / "bin").iterdir() if p.is_file()}  # noqa: E731
before = programs()
(app / "VERSION").write_text("0.1.0\n")
release(
    install_sh=(REPO / "install.sh").read_text(encoding="utf-8"),
    extra={
        "launchers/environment.sh": (REPO / "launchers/environment.sh").read_text(encoding="utf-8"),
        "requirements.txt": "nothing-like-this==1\n",
    },
)
assert update()[0] == "error" and prefix() == str(venv) and programs() == before and not leftovers()

shutil.rmtree(tmp)
print("update swap ok")
