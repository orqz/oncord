# SPDX-License-Identifier: GPL-3.0-or-later
"""Opening Phoenix for an account Discord hasn't given it to, and leaving everyone else alone."""

import copy
import json
import os
from datetime import UTC, datetime

from mitmproxy.test import tflow, tutils

from parity_common import oncord  # first: temp folders

import gateway
import phoenix_access

# as they are in Phoenix 2.0.101989, on all three systems
ACCESS, ACCESS_NOV = 0xDF53FB00, 0x1A0F14D5
ROLLOUT, ROLLOUT_NOV = 0x33979DDA, 0x64944111
OTHERS = [[123, 0, 2, 5], [456, 2, 8, 1, 3], [ROLLOUT_NOV, 0, 0, 1]]


def answer(*assignments):
    return {
        "assignments": {
            "1": {"42": {"evaluation_id": "e", "assignments": copy.deepcopy([*OTHERS, *assignments])}},
            "2": {"99": {"evaluation_id": "i", "assignments": [[ACCESS, 0, 0, 1]]}},
        },
        "installation": "99",
    }


def opened(data):
    """open_phoenix() on it, and what the account then has: {name: [variant, flags, ...]}."""
    changed = phoenix_access.open_phoenix(data)
    return changed, {a[0]: a[1:] for a in data["assignments"]["1"]["42"]["assignments"]}


def test_names():
    assert phoenix_access.murmur3("") == 0 and phoenix_access.murmur3("2026-11-phoenix-rollout") == ROLLOUT_NOV
    december = datetime(2026, 12, 31, tzinfo=UTC)
    names = phoenix_access._names("app-access", ["", "-desktop"], december)
    assert ACCESS in names and ACCESS_NOV in names
    assert phoenix_access.murmur3("2027-01-phoenix-app-access-desktop") in names  # next month's, already
    assert ROLLOUT in phoenix_access._names("rollout", ["-desktop"], december)


def test_opens_for_a_no():
    for given in ([], [[ACCESS, 0, 2, 7]], [[ACCESS, 2, 2, 7]], [[ACCESS, 1, 8, 7]], [[ROLLOUT, 2, 2, 7]]):
        data, before = answer(*given), answer(*given)
        changed, now = opened(data)
        assert changed and now[ACCESS][:2] == [1, 0] and now[ACCESS_NOV][:2] == [1, 0], given
        # nothing else moved: other experiments, the rollout, the installation's
        kept = data["assignments"]["1"]["42"]["assignments"][: len(OTHERS)]
        assert kept == OTHERS and now.get(ROLLOUT) == (given[0][1:] if given and given[0][0] == ROLLOUT else None)
        assert data["assignments"]["2"] == before["assignments"]["2"]
        assert not opened(data)[0], "a second look finds it open"


def test_leaves_a_yes_alone():
    for given in ([[ACCESS, 1, 2, 7]], [[ROLLOUT, 1, 2, 7]], [[ACCESS, 0, 2, 7], [ROLLOUT, 1, 2, 7]]):
        data = answer(*given)
        assert not phoenix_access.open_phoenix(data) and data == answer(*given), given


def test_newest_month_decides():
    november = phoenix_access.murmur3("2026-11-phoenix-app-access-desktop")
    changed, now = opened(answer([november, 1, 2, 7], [ACCESS, 0, 2, 7]))
    assert changed and now[ACCESS][0] == 1 and now[november] == [1, 2, 7]


def test_off_switches():
    try:
        oncord.CONFIG.write_text('{"phoenix_access": false}', encoding="utf-8")
        assert not opened(answer())[0]
        oncord.CONFIG.write_text("{}", encoding="utf-8")
        os.environ["ONCORD_PHOENIX_ACCESS"] = "0"
        assert not opened(answer())[0]
    finally:
        os.environ.pop("ONCORD_PHOENIX_ACCESS", None)
        oncord.CONFIG.write_text("{}", encoding="utf-8")  # not unlink(): on Windows a scanner may hold it
    assert opened(answer())[0]


def test_odd_data():
    odd = [None, [], {}, {"assignments": None}, {"assignments": {"1": []}}, {"assignments": {"1": {"42": None}}}]
    odd += [{"assignments": {"1": {"42": {"assignments": {}}}}}, {"assignments": {"2": {}}}]
    for data in odd:
        before = copy.deepcopy(data)
        assert not phoenix_access.open_phoenix(data) and data == before
    mixed = answer(["x", 1], [], [ACCESS], [None, 1, 2, 3], "y")
    assert phoenix_access.open_phoenix(mixed) and [ACCESS, 1, 0, 0] in mixed["assignments"]["1"]["42"]["assignments"]


def test_ready():
    ready = {"user": {"id": "42"}, "apex_experiments": answer()}
    assert gateway._on_ready(ready) and not gateway._on_ready(ready)
    assert [ACCESS, 1, 0, 0] in ready["apex_experiments"]["assignments"]["1"]["42"]["assignments"]


def _get(path, status=200):
    flow = tflow.tflow(resp=True)
    body = json.dumps(answer()).encode()
    flow.request = tutils.treq(method=b"GET", path=path.encode(), host="discord.com", port=443)
    flow.request.headers["host"] = "discord.com"
    flow.response = tutils.tresp(status_code=status, content=body)
    flow.response.headers["content-type"] = "application/json"
    oncord.request(flow)
    oncord.response(flow)
    return flow.response.json() != json.loads(body)


def test_request():
    assert _get("/api/v9/apex/experiments?surface=2")
    assert not _get("/api/v9/apex/experiments?surface=2", status=500)
    assert not _get("/api/v9/experiments?with_guild_experiments=true")


if __name__ == "__main__":
    test_names()
    test_opens_for_a_no()
    test_leaves_a_yes_alone()
    test_newest_month_decides()
    test_off_switches()
    test_odd_data()
    test_ready()
    test_request()
    print("phoenix access ok")
