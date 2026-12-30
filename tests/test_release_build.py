# SPDX-License-Identifier: GPL-3.0-or-later
"""The GitHub workflows: only the release jobs can write to the repo, what a release is built with is pinned, and
SHA256SUMS covers every file."""

import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from ruamel.yaml import YAML  # comes with mitmproxy

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))
import updater

yaml = YAML(typ="safe")
workflows = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / ".github/workflows").glob("*.yml")}
loaded = {name: yaml.load(text) for name, text in workflows.items()}
release = loaded["release.yml"]
CI = ROOT / "tools" / "ci"


def runs(workflow):
    return "\n".join(step.get("run", "") for job in workflow["jobs"].values() for step in job.get("steps", ()))


for name, workflow in loaded.items():
    write = {"pages": "write", "id-token": "write"} if name == "pages.yml" else {}
    assert workflow["permissions"] == {"contents": "read", **write}, name
    for job, about in workflow["jobs"].items():
        own = about.get("permissions")
        publishes = name == "release.yml" and job in ("release", "old-betas", "release-macos")
        publishes = publishes or (name, job) == ("beta.yml", "beta")  # it calls release.yml
        want = {"contents": "write"} if publishes else None
        if name == "mac-again.yml":
            want = {"actions": "write", "checks": "read", "contents": "read"}
        assert own == want, (name, job)
    for action in re.findall(r"uses: (?!\./)(.*)", workflows[name]):
        assert re.fullmatch(r"[\w/-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+", action), (name, action)
    assert not re.search(r"api repos/\S+/releases/latest", runs(workflow)), name


commands = runs(release)
assert "choco" not in commands and "-latest" not in str([j["runs-on"] for j in release["jobs"].values()])
assert "-latest" not in str(release["jobs"]["installer"]["strategy"])
installs = [line for line in commands.splitlines() if "pip install" in line]
assert len(installs) == 3 and all("--require-hashes" in line for line in installs), installs
assert re.search(r"^VERSION=\d+\nSHA256=[0-9a-f]{64}$", (CI / "llvm-mingw.sh").read_text(encoding="utf-8"), re.M)
assert "PackageHash" in (CI / "nsis.ps1").read_text(encoding="utf-8")


def pins(*files):
    text = "\n".join((ROOT / f).read_text(encoding="utf-8") for f in files).lower()
    return dict(re.findall(r"^([a-z0-9_.-]+)==([^ ;\\\n]+)", text, re.M))


# tools/ci/lock.sh was run after the last change to a requirements file
wanted = pins("requirements.txt", "requirements-windows.txt")
for lock, want in (
    ("windows-x64.txt", wanted),
    ("windows-arm64.txt", {**wanted, **pins("windows/arm64-overrides.txt")}),
    ("installer.txt", pins("tools/ci/installer.in")),
    ("bundle-linux.txt", pins("requirements.txt")),
    ("bundle-macos-arm64.txt", pins("requirements.txt")),
    ("bundle-macos-x86_64.txt", pins("requirements.txt")),
):
    have = pins(f"tools/ci/{lock}")
    assert want.items() <= have.items(), (lock, want.items() - have.items())
    entries = re.split(r"\n(?=[a-z0-9])", (CI / lock).read_text(encoding="utf-8"))[1:]
    assert len(entries) == len(have) and all("--hash=sha256:" in e for e in entries), lock


jobs = loaded["beta.yml"]["jobs"]
starts = re.search(r"^on:\n((?:  .*\n)+)", workflows["beta.yml"], re.M)[1]
assert starts == "  workflow_dispatch:\n", "a merge into dev must not publish anything"
assert set(jobs["beta"]["needs"]) == {"checks", "number"} and jobs["beta"]["uses"].endswith("/release.yml")
assert jobs["checks"] == {**jobs["checks"], "uses": "./.github/workflows/checks.yml"}
assert "macos-latest" not in workflows["checks.yml"], "GitHub often has no Mac free, and a beta waits for these"
assert "pull_request" in loaded["checks.yml"]["on"], "a pull request from a fork has no other checks here"
assert not any("pull_request_target" in text for text in workflows.values()), "it would give a fork's code our secrets"
for job, about in release["jobs"].items():
    if "VERSION" in runs({"jobs": {job: about}}) or job in ("windows-arm64", "windows"):
        assert about["steps"][1]["run"] == 'echo "$BETA" > VERSION', job
        assert about["steps"][1]["if"] == "inputs.version", job
publish = next(s for s in release["jobs"]["release"]["steps"] if s.get("id") == "publish")["with"]
assert publish["prerelease"] == "${{ contains(env.TAG, '-') }}"
assert publish["make_latest"] == "${{ !contains(env.TAG, '-') }}"
guard = release["jobs"]["release"]["steps"][0]
assert guard["if"] == "inputs.version"
if sys.platform == "linux":
    for version, fine in (("0.2.3-beta.4", True), ("0.2.3", False), ("0.2.3-beta.x", False), ("", False)):
        done = subprocess.run(["bash", "-ec", guard["run"]], env={"BETA": version, "PATH": "/usr/bin:/bin"})
        assert (done.returncode == 0) == fine, version


steps = release["jobs"]["release"]["steps"]
script = "\n".join(s["run"] for s in steps if "cd out" in s.get("run", "")).replace("cd out", "cd $OUT")
published = next(s for s in steps if "action-gh-release" in s.get("uses", ""))["with"]["files"].split()
built = [
    "oncord-installer.exe",
    "oncord-installer-linux",
    "oncord-installer-linux-arm64",
    "oncord-installer-linux.tar.gz",
    "oncord-installer-linux-arm64.tar.gz",
    "oncord-setup.exe",
    "oncord-setup-arm64.exe",
    "oncord-linux.tar.gz",
    "oncord-update-linux-x86_64.tar.gz",
    "oncord-update-linux-arm64.tar.gz",
]
built_on_mac = [
    "oncord-macos.zip",
    "oncord-update-macos-arm64.zip",
    "oncord-update-macos-x86_64.zip",
    "oncord-installer-macos.zip",
]
mac_script = release["jobs"]["release-macos"]["steps"][-1]["run"].replace("cd out", "cd $OUT")
if sys.platform == "linux":

    def names_and_sums(files, script=script, out=None):
        out = out or Path(tempfile.mkdtemp(prefix="oncord-release-"))
        for name in files:
            (out / name).write_text(name)
        done = subprocess.run(
            ["bash", "-e", "-c", script], env={"OUT": out.as_posix(), "PATH": "/usr/bin:/bin"}, capture_output=True
        )
        return out, done.returncode

    out, code = names_and_sums(built)
    assert code == 0 and {f"out/{p.name}" for p in out.iterdir()} == set(published), published
    # gh is a stand-in here
    _, code = names_and_sums(built_on_mac, "gh() { :; }\n" + mac_script, out)
    assert code == 0
    urls = {p.name: p.as_uri() for p in out.iterdir()}
    updater._get = lambda url, timeout=0: updater.urllib.request.urlopen(url)  # the files are on this PC
    for name in urls.keys() - {"SHA256SUMS"}:
        assert updater.published_sha256(urls, name, "9.0") == updater._sha256(out / name), name
    asked = {updater.WINDOWS_ARM64_ASSET, *(n for names in updater.ASSETS.values() for n in names)}
    asked |= {name.format(cpu) for name in updater.OWN_PYTHON.values() for cpu in ("x86_64", "arm64")}
    assert asked <= urls.keys()
    pages = "".join(page.read_text(encoding="utf-8") for page in (ROOT / "site").rglob("*.html"))
    linked = set(re.findall(r'latest/download/([^"]+)', pages))
    assert len(linked) > 3 and linked <= urls.keys(), linked - urls.keys()
    for files in (*([f for f in built if f != gone] for gone in built), [*built, "oncord-new.exe"]):
        assert names_and_sums(files)[1] != 0, files

    build = next(s["run"] for s in release["jobs"]["installer"]["steps"] if s.get("name") == "Build (Linux)")
    for kind, fine in (("LSB executable", True), ("LSB pie executable", False)):
        stand_ins = f"""
            pyinstaller() {{ mkdir -p dist "build/$name"; cp /bin/true "dist/$name"; touch "build/$name/PKG-00.toc"; }}
            pyi-makespec() {{ echo "pyz = 1" > $name.spec; }}
            file() {{ echo "$1: ELF 64-bit {kind}, x86-64"; }}
        """
        with tempfile.TemporaryDirectory() as folder:
            env = {"PATH": "/usr/bin:/bin", "RUNNER_TEMP": folder}
            done = subprocess.run(["bash", "-e", "-c", stand_ins + build], cwd=folder, env=env, capture_output=True)
            assert (done.returncode == 0) == fine, done.stderr
            packed = [*Path(folder).glob("oncord-installer-linux*.tar.gz")]
            assert len(packed) == fine
            for file in packed:
                with tarfile.open(file) as tar:
                    assert [(m.name, m.mode, m.uid) for m in tar] == [("Install oncord", 0o755, 0)]

print("release build ok")
