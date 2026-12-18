import re
import textwrap

from oncord_api import outgoing_message, set_json_body

NAME = "Unindent"
DESCRIPTION = "Remove the shared indentation in code blocks you send"
ENABLED_BY_DEFAULT = False

BLOCK = re.compile(r"```([^\n`]*)\n(.*?)```", re.S)


def fix(text):
    return BLOCK.sub(lambda m: "```{}\n{}```".format(m.group(1), textwrap.dedent(m.group(2))), text)


def on_request(req):
    body = outgoing_message(req)
    if isinstance(body, dict) and isinstance(body.get("content"), str) and "```" in body["content"]:
        new = fix(body["content"])
        if new != body["content"]:
            body["content"] = new
            set_json_body(req, body)
