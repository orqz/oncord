# SPDX-License-Identifier: GPL-3.0-or-later
"""pytest support for tests/ and plugins/<name>/test*.py.

The test files are scripts that share state through module globals, so each runs in its own child process: by pytest if
it has test_* functions, else as a script. To collect one file normally:

    ONCORD_TEST_CHILD=1 python -m pytest plugins/unindent/test.py
"""

import ast
import os
import subprocess
import sys

import pytest

CHILD = "ONCORD_TEST_CHILD"


def pytest_pycollect_makemodule(module_path, parent):
    if os.environ.get(CHILD) or not module_path.name.startswith("test"):
        return None
    return ScriptFile.from_parent(parent, path=module_path)


class ScriptFile(pytest.File):
    def collect(self):
        yield ScriptRun.from_parent(self, name=self.path.parent.name + "/" + self.path.stem)


class ScriptRun(pytest.Item):
    def runtest(self):
        tree = ast.parse(self.path.read_text(encoding="utf-8"))
        has_tests = any(isinstance(n, ast.FunctionDef) and n.name.startswith("test") for n in tree.body)
        if has_tests:
            cmd = [sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider", str(self.path)]
        else:
            cmd = [sys.executable, str(self.path)]
        env = dict(os.environ, **{CHILD: "1"})
        r = subprocess.run(
            cmd,
            cwd=os.path.dirname(os.path.abspath(__file__)),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if r.returncode != 0:
            raise ScriptFailed(" ".join(cmd[1:]), r.returncode, r.stdout + r.stderr)
        skipped = [line for line in r.stdout.splitlines() if line.startswith("SKIPPED:")]
        if skipped:  # a file that can't run here says so and exits 0 (test_live_gateway, test_installer)
            pytest.skip(skipped[0][len("SKIPPED:") :].strip())

    def repr_failure(self, excinfo):
        if isinstance(excinfo.value, ScriptFailed):
            what, code, out = excinfo.value.args
            return f"{what} exited with {code}:\n{out}"
        return super().repr_failure(excinfo)

    def reportinfo(self):
        return self.path, None, self.path.name


class ScriptFailed(Exception):
    pass
