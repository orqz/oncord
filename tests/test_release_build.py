# SPDX-License-Identifier: GPL-3.0-or-later
"""The GitHub workflows: only the release jobs can write to the repo, what a release is built with is
pinned, and SHA256SUMS covers every file."""

import re
import subprocess
import sys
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
        assert own == ({"contents": "write"} if publishes else None), (name, job)
    for action in re.findall(r"uses: (?!\./)(.*)", workflows[name]):
        assert re.fullmatch(r"[\w/-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+", action), (name, action)
    assert not re.search(r"api repos/\S+/releases/latest", runs(workflow)), name

# the release's own tools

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
):
    have = pins(f"tools/ci/{lock}")
    assert want.items() <= have.items(), (lock, want.items() - have.items())
    entries = re.split(r"\n(?=[a-z0-9])", (CI / lock).read_text(encoding="utf-8"))[1:]
    assert len(entries) == len(have) and all("--hash=sha256:" in e for e in entries), lock

# betas: only when the checks passed, never "latest", and with their number in every build

jobs = loaded["beta.yml"]["jobs"]
assert set(jobs["beta"]["needs"]) == {"checks", "number"} and jobs["beta"]["uses"].endswith("/release.yml")
assert jobs["checks"] == {**jobs["checks"], "uses": "./.github/workflows/checks.yml", "with": {"without_mac": True}}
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

# SHA256SUMS

steps = release["jobs"]["release"]["steps"]
script = "\n".join(s["run"] for s in steps if "cd out" in s.get("run", "")).replace("cd out", "cd $OUT")
published = next(s for s in steps if "action-gh-release" in s.get("uses", ""))["with"]["files"].split()
built = [
    "oncord-installer.exe",
    "oncord-installer-linux",
    "oncord-installer-linux-arm64",
    "oncord-setup.exe",
    "oncord-setup-arm64.exe",
    "oncord-linux.tar.gz",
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
    # the Mac files come later, onto the same list (gh is a stand-in here)
    _, code = names_and_sums(["oncord-macos.zip", "oncord-installer-macos.zip"], "gh() { :; }\n" + mac_script, out)
    assert code == 0
    urls = {p.name: p.as_uri() for p in out.iterdir()}
    for name in urls.keys() - {"SHA256SUMS"}:
        assert updater.published_sha256(urls, name, "9.0") == updater._sha256(out / name), name
    asked = {updater.WINDOWS_ARM64_ASSET, *(n for names in updater.ASSETS.values() for n in names)}
    assert asked <= urls.keys()
    # a file is missing, or there is one that isn't on the list: nothing is published
    for files in (*([f for f in built if f != gone] for gone in built), [*built, "oncord-new.exe"]):
        assert names_and_sums(files)[1] != 0, files

print("release build ok")
