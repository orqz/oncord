<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Voice Narrator

Windows and macOS speak with their own voice, so there is nothing to install. Linux uses the first of `spd-say`,
`espeak-ng` and `espeak` that is installed; many systems have one.

"Use eSpeak" speaks with [eSpeak NG](https://github.com/espeak-ng/espeak-ng) instead, if you have it.

"Show Voices" asks your speech program which voices it has, and shows them as buttons, those in your computer's language
first. The Test buttons say each message with that voice, volume and speed. A voice that Windows no longer has gives the
usual one.

One sentence is spoken at a time and three more can wait. When many people join at once, the oldest of those are left
out. It goes quiet when you leave the channel or switch the plugin off.

Messages can hold `{{USER}}`, `{{DISPLAY_NAME}}`, `{{NICKNAME}}` and `{{CHANNEL}}`. An empty one says nothing.

Port of Vencord's [vcNarrator](https://github.com/Vendicated/Vencord/tree/main/src/plugins/vcNarrator).
