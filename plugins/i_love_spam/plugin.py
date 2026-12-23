# SPDX-License-Identifier: GPL-3.0-or-later
"""Shows messages from people Discord marks as spammers.
The mark is a user flag, which is cleared on every user Discord sends."""

from oncord_api import walk

NAME = "ILoveSpam"
DESCRIPTION = "Shows messages that Discord hides as likely spam"
CATEGORY = "Chat"
SPAMMER = 1 << 20


def unflag(d):
    if "username" not in d:
        return False
    hit = False
    for k in ("public_flags", "flags"):
        v = d.get(k)
        if isinstance(v, int) and v & SPAMMER:
            d[k] = v & ~SPAMMER
            hit = True
    return hit


def on_dispatch(event, data):
    return walk(data, unflag)


on_resend = on_dispatch  # copies of messages that other plugins send again


def on_response(req, data):
    return walk(data, unflag)
