<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Message Logger

In the right-click menus, under "oncord":

- a message: **Message Edit History** (every version with its time, only you see it), **Toggle Deleted Highlight** and
  **Clear Message History**
- a person: **Clear Message Log** for your DM with them; a server: the same for all its channels

What you do with a deleted message (reply, react, pin, ...) isn't sent, since Discord no longer has it. Deleting it
clears it from the log. The log is only in memory and is gone when oncord restarts.

Port of Vencord's [messageLogger](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLogger).
