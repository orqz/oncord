# SPDX-License-Identifier: GPL-3.0-or-later
"""Lets an account use Phoenix before Discord's rollout has reached it.

Phoenix shows "No Access" unless one of two experiments, app access and rollout, has variant 1. Only app access is
changed, and only for an account Discord hasn't let in. They come in READY and GET /apex/experiments:

    {"assignments": {"1": {user id: {"evaluation_id": ..., "assignments": [
        [murmur3 of the experiment's name, variant, flags, revision, ...], ...]}}}}

"phoenix_access": false in settings.json, or ONCORD_PHOENIX_ACCESS=0, turns this off.
"""

import os
from datetime import UTC, datetime

from logs import log
from settings_store import settings

USER_UNIT = "1"  # the other units are installations, servers and custom ones
YES = 1  # both experiments' variant that opens Phoenix
LEGACY = 2  # the rollout's variant that switches back to the old app
ELIGIBILITY_ONLY = 8  # flag
FIRST_MONTH = 2026 * 12 + 10  # November 2026, counted in months


def enabled():
    return os.environ.get("ONCORD_PHOENIX_ACCESS") != "0" and settings().get("phoenix_access") is not False


def murmur3(text):
    """32-bit murmur3 with seed 0, how Discord names an experiment in its answers."""
    data, mask, h = text.encode(), 0xFFFFFFFF, 0
    for i in range(0, len(data), 4):
        k = int.from_bytes(data[i : i + 4], "little") * 0xCC9E2D51 & mask
        h ^= (k << 15 | k >> 17) * 0x1B873593 & mask
        if i + 4 <= len(data):
            h = ((h << 13 | h >> 19) * 5 + 0xE6546B64) & mask
    h ^= len(data)
    h = (h ^ h >> 16) * 0x85EBCA6B & mask
    h = (h ^ h >> 13) * 0xC2B2AE35 & mask
    return h ^ h >> 16


def _names(kind, suffixes, now=None):
    """The hashes of an experiment's names. Discord starts one now and then, named after its month, so
    every month until the next one is listed: Phoenix ignores unknown hashes."""
    now = now or datetime.now(UTC)
    months = range(FIRST_MONTH, now.year * 12 + now.month + 1)
    return [murmur3(f"{m // 12}-{m % 12 + 1:02}-phoenix-{kind}{s}") for m in months for s in suffixes]


def open_phoenix(answer):
    """Say yes to app access in an experiments object, in place. True if it changed."""
    if not enabled():
        return False
    units = answer.get("assignments") if isinstance(answer, dict) else None
    users = units.get(USER_UNIT) if isinstance(units, dict) else None
    lists = [u.get("assignments") for u in users.values() if isinstance(u, dict)] if isinstance(users, dict) else []
    lists = [found for found in lists if isinstance(found, list)]
    if not lists:
        log.info("phoenix access: no account's experiments in this answer, nothing changed")
    return any([_open_for(found) for found in lists])


def _open_for(assignments):
    given = {a[0]: a for a in assignments if isinstance(a, list) and len(a) >= 4 and isinstance(a[0], int)}

    def variant(name):
        """An assignment that only says "could be in it" counts as none, as in Phoenix."""
        return given[name][1] if name in given and not given[name][2] & ELIGIBILITY_ONLY else None

    access = rollout = None
    for month in reversed(list(zip(_names("app-access", ["-desktop"]), _names("rollout", ["-desktop"]), strict=True))):
        access, rollout = map(variant, month)
        if (access, rollout) != (None, None):
            break  # the newest one Discord has decided
    if YES in (access, rollout):
        log.info("phoenix access: given by Discord (access %s, rollout %s), nothing changed", access, rollout)
        return False
    for name in _names("app-access", ["", "-desktop"]):
        if name not in given:
            assignments.append([name, YES, 0, 0])
        elif variant(name) != YES:
            given[name][1:3] = [YES, 0]  # no flags: Phoenix doesn't report it back as Discord's choice
    log.info("phoenix access: not given by Discord (access %s, rollout %s), opened", access, rollout)
    if rollout == LEGACY:
        log.warning("phoenix access: this account's rollout says the old app, so Phoenix may still switch back to it")
    return True
