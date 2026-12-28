<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Message Logger

Right-click an edited message and choose **oncord** → **Message Edit History** to see each version with its time.
Only you see it. **Clear Message History** appears in red above **Report Message** when available.

Right-click a server and choose **Clear Message Log** above **Report Server** to clear the log for all its channels.
For a DM, right-click the person and choose **oncord** → **Clear Message Log**.
On a deleted message, **Toggle Deleted Highlight** stays under **oncord**.

What you do with a deleted message (reply, react, pin, ...) isn't sent, since Discord no longer has it. Deleting it
clears it from the log. The log is only in memory and is gone when oncord restarts.

Port of Vencord's [messageLogger](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLogger).
