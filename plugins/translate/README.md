<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Translate

When you click Translate, that message's text goes to Google (translate.googleapis.com). The button in the chat bar
translates what you send: while it's on (it's off by default), the text of every message you send goes to Google first, and
the chat gets the translation. If Google doesn't answer within 5 seconds, or its translation breaks a mention, an emoji or
a link, your message is sent as you wrote it and a notice says so. Edits aren't translated. Nothing else goes there.

The address needs no key, but Google doesn't document it, so it can stop working or refuse you after many translations.

Port of Vencord's [translate](https://github.com/Vendicated/Vencord/tree/main/src/plugins/translate).
