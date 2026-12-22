<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Custom Commands

Write your messages in the settings as `name = message`, separated by semicolons:

    greet = Hello {{who}}; bye = See you {{when=tomorrow}}

`.greet Ven` sends "Hello Ven", `.bye` sends "See you tomorrow". With more than one blank, name them:
`.greet who=Ven; mood=happy`. `\n` is a line break, and `ephemeral=true` shows the result only to you.

Port of Vencord's [customCommands](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customCommands).
