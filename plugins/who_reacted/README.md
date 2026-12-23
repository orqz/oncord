<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Who Reacted

Discord's own app asks who reacted only when you open the list. This plugin asks for every reaction on screen, each once
and up to 20 times a minute, so of all plugins it is the one most likely to draw attention to an account. A message with
more than 8 different reactions shows none, and nothing is asked for it.

Up to five avatars, then how many more there are ("+41"). A click on an avatar opens that person's profile. Anywhere else
in the reaction, also on the number, it adds or removes yours as usual.

| Setting | |
|---|---|
| Click for profiles | Off: a click on an avatar counts for the reaction too. |
| Most reactions | 1 to 10 different ones per message, 8 at first. |
| Most people | For small groups only: a reaction that more people gave shows nobody. 0 is no limit. |
| Not where you can't write | Leaves out channels like announcements. |

What a setting hides isn't asked for either. With NoBlockedMessages on, people you blocked aren't among the avatars.

Port of Vencord's [whoReacted](https://github.com/Vendicated/Vencord/tree/main/src/plugins/whoReacted).
