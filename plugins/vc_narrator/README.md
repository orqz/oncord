<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Voice Narrator

Windows and macOS speak with their own voice, so there is nothing to install. Linux uses the first of `spd-say`,
`espeak-ng` and `espeak` that is installed; many systems have one.

"Use eSpeak" speaks with [eSpeak NG](https://github.com/espeak-ng/espeak-ng) instead, if you have it.

"Voice" is the name of a voice your speech program has, such as `Microsoft Zira Desktop` on Windows or `Samantha` on
macOS. On macOS, `say -v '?'` lists them. A name that Windows doesn't have gives the usual voice.

One sentence is spoken at a time and three more can wait. When many people join at once, the oldest of those are left
out. It goes quiet when you leave the channel or switch the plugin off.

Messages can hold `{{USER}}`, `{{DISPLAY_NAME}}`, `{{NICKNAME}}` and `{{CHANNEL}}`. An empty one says nothing.

Port of Vencord's [vcNarrator](https://github.com/Vendicated/Vencord/tree/main/src/plugins/vcNarrator).
