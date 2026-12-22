# SPDX-License-Identifier: GPL-3.0-or-later

import re
from pathlib import Path

NATIVE = Path(__file__).resolve().parent.parent / "preload" / "native"
SOURCES = "\n".join(
    p.read_text(encoding="utf-8")
    for p in sorted([*NATIVE.glob("*.h"), *(NATIVE.parent.parent / "plugins").glob("*/native.*")])
)

# limit: the calls that take one place each
USES = {
    "CR_MAX_TABLES": r'\bcr_table\("',
    "CR_MAX_CALLBACKS": r"\bcr_hook_(?:names|labels|replies)\(b,",
    "CP_MAX_CBS": r"\bcp_install\(b,",
    "RD_MAX_TICKS": r"\brd_on_tick\(\w+\)",
}


def test_room_for_every_plugin():
    for limit, call in USES.items():
        room = int(re.search(rf"#define {limit} (\d+)", SOURCES).group(1))
        used = len(re.findall(call, SOURCES))
        assert 0 < used <= room, f"{limit} is {room}, the plugins use {used}"
        print(f"{limit}: {used} of {room}")


def test_room_for_every_file():
    preload = NATIVE.parent
    files = (preload / "core" / "files.c").read_text(encoding="utf-8")
    room = int(re.search(r"#define NF_MAX_FILES (\d+)", files).group(1))
    code = (
        "\n".join(
            p.read_text(encoding="utf-8")
            for d in ("core", "ui")
            for p in sorted((preload / d).glob("*.[ch]"))
            if p.name != "files.c"
        )
        + "\n"
        + SOURCES
    )
    calls = re.findall(r"\bnf_changed\((\w+(?:->\w+)?),", code)
    used = len(re.findall(r'\bcr_table\("', SOURCES)) + sum(1 for c in calls if c != "t->path")
    assert "t->path" in calls and 0 < used <= room, f"NF_MAX_FILES is {room}, the files read are {used}"
    cr_room = int(re.search(r"#define CR_MAX_TABLES (\d+)", SOURCES).group(1))
    assert cr_room + len(calls) - 1 <= room, "nf_seen must have room for every chat_rows table"
    print(f"NF_MAX_FILES: {used} of {room}")


if __name__ == "__main__":
    test_room_for_every_plugin()
    test_room_for_every_file()
