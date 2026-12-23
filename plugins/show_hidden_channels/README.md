<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Show Hidden Channels

Lists the channels you can't open, and who can if Discord says so.

Discord hides most of them well: it sends that a channel is there, its kind, its category and its place, but not its
name or which roles can see it. Those show as "No Access". Clicking one says what is known; nothing in it can be read.

## Files

- `plugin.py`: the part in the proxy. How it works is described at its top.
- `native.c`: the part inside Discord, with its addresses in `native.addr.h` (Linux and Windows so far)
- `test.py`: its tests
- `core/hidden_channels.py`: answers what Phoenix asks about these channels, so that Discord isn't asked

Port of Vencord's [showHiddenChannels](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showHiddenChannels).
