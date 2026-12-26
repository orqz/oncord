<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Fake Nitro

Pick an animated emoji, or an emoji or sticker from another server, as if you had Nitro. Discord gets an ordinary link
to its picture and shows that to everyone as a small image. Nothing else of Nitro is unlocked, and with Nitro your
messages go out as they are.

- Your chat bar shows the emoji itself, the sent message has the link.
- Pictures come below the text, and only for the first few links of a message.
- Where a server doesn't allow emojis or stickers from outside, they stay locked.
- Where you can't post links with a preview, or the message would get longer than 2000 characters, it's sent as it is
  and a notice says so.
- Lottie stickers have no picture to link to, so they stay locked. Moving APNG stickers may stand still.
- Reactions and statuses can't hold a link, so nothing changes there.
- An emoji in code, or after a backslash, is left as you wrote it.

Links to emojis and stickers, from anybody and in your own messages, are shown as the emoji or sticker. This only changes
what you see: copying, editing and replying use the message as it was written.

- "Show links as emojis" in the settings switches it off. Messages you already see change when you open the channel again.
- A link whose text has spaces, like `[look at this](link)`, stays a link.
- In search results and in the preview above a reply, links stay links.
- A sticker that was added by editing a message shows as a picture.

Port of Vencord's [fakeNitro](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fakeNitro).
