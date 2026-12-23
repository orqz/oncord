# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds search filters that Discord's API takes but its search box doesn't offer.

Phoenix leaves an unknown filter in the text (`content=`); on_request moves it to a query parameter of its own. It's
typed includeNsfw: or include_nsfw:, in any case. With a value that doesn't fit it stays text.
"""

import re

NAME = "BetterSearch"
DESCRIPTION = "Adds hidden search filters, such as repliedToUserId and mentionEveryone"
CATEGORY = "Chat"
HOW = "Type them into Discord's search"
RESTART_NEEDED = False

SEARCH = re.compile(r"^/(?:guilds|channels)/\d+/messages/search$")

YES_NO = "true|false"
ID = "[0-9]{17,20}"
WORD = r"\S+"
TO_100 = "100|[1-9]?[0-9]"
PARAMETERS = {  # what a value looks like -> Discord's search parameters that take one
    ID: ("replied_to_user_id", "replied_to_message_id", "mentions_role_id", "command_id"),
    YES_NO: ("mention_everyone", "include_nsfw"),
    WORD: ("command_name", "embed_type", "embed_provider"),
    TO_100: ("slop",),
}
FILTER = re.compile(
    r"(?<!\S)(?:"
    + "|".join(
        rf"{name.replace('_', '_?')}:\s*(?P<{name}>{value})" for value, names in PARAMETERS.items() for name in names
    )
    + r")(?!\S)",
    re.I,
)


def extract(text):
    """(text without the filters, [(query parameter, value)])."""
    found = []

    def take(m):
        name, value = m.lastgroup, m[m.lastgroup]
        found.append((name, value.lower() if name in PARAMETERS[YES_NO] else value))
        return ""

    rest = FILTER.sub(take, text)
    return " ".join(rest.split()), found


def on_request(req):
    if req.method != "GET" or not SEARCH.match(req.oncord_path):
        return None
    items = list(req.query.items(multi=True))
    content = [v for k, v in items if k == "content"]
    if not content:
        return None
    rest, found = extract(" ".join(content))
    if not found:
        return None
    items = [(k, v) for k, v in items if k != "content"]
    if rest:
        items.append(("content", rest))
    req.query = items + found
    return None
