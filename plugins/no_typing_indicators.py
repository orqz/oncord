from oncord_api import DROP

NAME = "NoTypingIndicators"
DESCRIPTION = "Don't show when other people are typing"
ENABLED_BY_DEFAULT = False


def on_dispatch(event, data):
    if event == "TYPING_START":
        return DROP
