# Checking plugins in a signed-in Discord

The tests run signed out, so what a plugin does to real messages, people and calls is checked by hand, after a Phoenix update
or when you changed one. One row per plugin, then longer steps for a few.

- Start with `ONCORD_DEBUG=1`: the log then says what each native plugin hooked. Switch on one plugin at a time.
- **acts** under "Needs" means that it sends something or changes your account, status or a server. Do those only on an
  account and in a server where that's fine. Nothing else here is seen by others.
- In the chat bar, clear what you typed and don't press Enter.

| Plugin | What to do, and what must be seen | Needs |
|---|---|---|
| AccountPanelServerProfile | Open a server, right-click your avatar or name at the bottom left: your profile in that server opens (roles, "Edit Profile"). Again: it closes. A left click opens your usual card. In your DMs both do what they always did, and the microphone's and the cog's menus are as before. With "Swap the clicks" on, left and right change places. |  |
| AddAttachments | Point at a message of yours: an arrow up beside the smiley, "Add Files". Click it and pick two small files in the system's window, which must open in front of Discord and have the keyboard: type a file name straight away, nothing lands in the chat. A dialog names both: "Cancel" does nothing. Again, and "Add 2 Files": both are on the message, and what it had before is still there. The same from its menu, oncord ▸ "Add Files". A file over your limit: a notice says it's too large, and the message stays as it was. No button on other people's messages. | **acts**: uploads, edits your message |
| AlwaysAnimate | Restart. An animated emoji moves without hovering it. Turn on Avatars and Server icons, restart: they move in chat, the member list and the server list with the mouse elsewhere. Server banners: still moving 10 seconds after opening the server, and stops within 5 when switched off. | someone with an animated avatar/emoji, a server with an animated icon and banner |
| AlwaysExpandRoles | Restart. Open the profile of someone with many roles: every role shows, no "+N". |  |
| AlwaysTrust | Restart. Click a link to a site you never opened (no "are you sure"); a `steam://` link still asks. |  |
| AnonymiseFileNames | Add two files: each has a face with glasses beside the bin. Click the first one's: an ID card, and its tooltip says "Give It a Random Name". Send: the first keeps its name, the second gets a random one. | **acts**: uploads |
| AutoDndWhilePlaying | Changes your status when a game starts. | **acts**: changes status |
| BetterFolders | Open a server folder: its servers show in a bar beside the list, which doesn't move. Click one, right-click one, scroll. Open another folder: the first closes. Turn the bar off in the settings: the folder is open in the list. | two server folders |
| BetterGifAltText | Read-only check: hover a GIF someone sent after it's on; its description is its name or tags. Your own GIFs only change when you send one. | someone sends a GIF |
| BetterGifPicker | Open the GIF picker (GIFs tab, or Ctrl+G): it opens on Favorites; Back goes to the front page. |  |
| BetterRoleContext | Right-click a role mention, or a role in a profile: "Copy Role Colour" and "Open Role Icon" (only on a role with an icon) are in the menu itself. Paste the colour somewhere local. | a role mention or a profile with roles |
| BetterRoleDot | Click the coloured dot of a role in a profile: a notice names the colour, in the format set (hex/rgb/hsl); paste it. The role's menu has "Copy Role Colour" too; with BetterRoleContext on, it shows once. | a profile with roles |
| BetterSearch | Search messages with a hidden filter (e.g. `has:sound`); results arrive. Searching sends nothing. Its settings list the ten filters. |  |
| BetterSessions | A login from another device: a notice names its system, app and place. Open Discord's Devices page, name one of the devices in the plugin's settings, open Devices again: the name shows beside its system. | a new login |
| BetterUploadButton | Click the chat bar's +: the file picker opens (cancel it). Shift+click: Phoenix's menu. |  |
| BiggerStreamPreview | Right-click someone who is streaming: "Open Stream Picture" is in the menu itself and opens Discord's own picture viewer. Escape closes it. | someone streaming |
| BlurNSFW | Open an age-restricted channel with pictures: they're spoilers from the first moment until clicked, in its pins and in search too. In a normal channel with pictures that you open for the first time, they may be covered for a moment and then clear up; the second time and after a restart they never are. | an NSFW channel |
| CallTimer | Join a voice channel alone: "In voice for 00:05" counts up above your account. | voice call (alone is fine) |
| CharacterCounter | Type in the chat bar without sending: a count appears and turns yellow/orange/red near the limit. Clear the box. |  |
| ClearURLs | A link sent with `?utm_source=x&id=2` arrives with `?id=2` only. | **acts**: sends |
| ClientTheme | Pick a colour in its settings: backgrounds tint. |  |
| ColorSighted | Restart. Status dots are plain circles (no moon/minus shapes). |  |
| ContextMenuAPI | Right-click a person, a server icon, a role mention: an "oncord ▸" row lists the entries of plugins that are on. |  |
| CopyEmojiMarkdown | Right-click a custom emoji in a message's text: "Copy Emoji Code"; paste locally. The same on a built-in one copies the character. For reactions: oncord ▸ "Copy Emoji Codes". | a message with a custom emoji |
| CopyFileContents | Mouse on a message with a text file: the copy button; paste locally. | a message with a .txt file |
| CopyUserURLs | Right-click a person: "Copy Profile Link" is in the menu itself; paste locally. |  |
| CustomCommands | In its settings click Add, write `hi = Hello there` and click Save: `.hi` shows below with Edit and Delete. Then send `.hi`: it arrives as `Hello there` (a `.` because "/" opens Discord's own command picker). | **acts**: sends |
| CustomIdle | Changes when you go idle (your status). With Stay idle on, come back after being idle: a notice says you're still idle, and right-clicking yourself has Exit Idle. | **acts**: changes status |
| CustomRPC | Shows an activity on your profile to others. | **acts**: changes presence |
| Dearrow | A YouTube link in the chat you have open shows the DeArrow title/thumbnail. Mouse on it: the arrow button brings the original back, and DeArrow's again. | a YouTube link in chat |
| Decor | Someone with a Decor decoration shows it on their avatar. | someone using Decor |
| DisableCallIdle | Stay alone and silent in a voice channel past the idle timeout: you aren't moved or disconnected. | voice call (long wait) |
| DontRoundMyTimestamps | Restart. Relative times show whole units ("7 years" for 7.6). |  |
| EditUsers | Right-click a person: oncord ▸ "Edit Name and Picture". Type a name, a picture (a web address or a file) and a colour such as #ff8800, then Save: their messages and the member list show it at once, only for you. Tab goes to the next field, Escape closes. "Undo All Changes" in the same window brings everything back. |  |
| ExpressionManager | Right-click a custom emoji in a message: "Clone This Emoji" ▸ lists this server and those where you may add emojis. A click asks in a notice, with the names. Only "Yes, Add 1 Emoji to ..." (same emoji menu, within 30 s) adds it. oncord ▸ "Clone Emojis Into This Server" does the same for a whole message. | **acts** on the yes: changes a server |
| FakeNitro | Without Nitro: open the emoji picker, emojis of other servers aren't grey any more. The steps are below. | **acts**: sends; an account without Nitro, two servers |
| FakeProfileThemes | Someone using it shows the colours. In its settings pick two colours and click Copy Text for My Bio, paste it at the end of your bio: another person with the plugin sees them. | **acts**: changes your profile |
| FavoriteEmojiFirst | Type `:` and a few letters of a favourite that isn't the first suggestion: it is now. Switched off, the order is Phoenix's again. | a favourite emoji |
| ForceOwnerCrown | In a big server, the owner's name in the member list has the crown. | a big server |
| FriendInvites | Right-click your own name: oncord ▸ "Copy New Friend Invite Link", "Show Friend Invite Links" (a dialog with uses and end; its button copies), then "Cancel All Friend Invite Links"; none is in other people's menus. | **acts**: changes your account |
| FullSearchContext | Search messages, right-click a result: oncord ▸ has the message menu entries. |  |
| GameActivityToggle | The controller left of the microphone, in the bottom left. A click makes it red and crossed out: friends no longer see your game. Its tooltip says "Show game activity". Another click brings the game back. With a narrower channel list the button gets smaller, then it is in a row above your name with "Game activity on" or "off", as with the width Discord starts with. | **acts**: your status |
| GifPaste | Pick a GIF in the picker: its link lands in the chat bar, not sent. Clear the box. |  |
| GifProviderSwitcher | With your own Giphy key set, the GIF picker fills from Giphy. | an API key |
| GreetStickerPicker | Using it sends a sticker. | **acts**: sends |
| HideActivities | People's games/music vanish from the member list and profiles. | someone with an activity |
| HideMedia | Mouse on a message with a picture: the crossed eye. Media gone, "Media hidden" in its place. The eye brings it back. The same with a sticker, also after you were in another channel. A double click counts as one click. | a message with media, one with a sticker |
| IgnoreActivities | Start a game: its settings have a switch for it. Switch it on: another person no longer sees the game (changes presence). | **acts**: changes your account |
| ILoveSpam | A message Discord flagged as spam shows normally. | a spam-flagged message (rare) |
| ImageFilename | Mouse on a message with pictures: rest on the picture button, its tooltip is the file name. | a message with pictures |
| ImageLink | Restart. A message that is only a picture link shows the link text too. | such a message |
| InAppNotices | Switch any RESTART plugin: a banner bottom-right says to restart. |  |
| IrcColors | Names in chat and in the member list get distinct colours, the same person the same one. |  |
| JumpToTop | Click the arrow at the top of a long channel, left of the pins: it goes to the first message. The same in a DM and a thread. Right-click a message: oncord ▸ "Copy Link to First Message"; paste locally. |  |
| KeywordNotify | Put a word in its settings; when someone writes it, a notice says who and where. | someone writes the word |
| LoadingQuotes | Sign out and in, or restart on a very slow connection: under "Did you know" is an oncord line. A normal restart shows no such screen. |  |
| MemberCount | Open a server with the member list showing: online, all members and people in voice stand above it, in a private channel and a thread with that list's own online count. A server icon's tooltip has the numbers under the name. Switch it off: both go. Right-click a server: oncord ▸ "Count Members": a notice with total and online. |  |
| MentionAvatars | A message with an @mention shows the person's round avatar before it, and a mentioned role two little people (or its icon) after its name, in its colour. | a message with both mentions |
| MessageClickActions | Double-click someone's message: reply starts; your own: edit starts. Press Esc, don't send. |  |
| MessageLatency | A message that arrived late shows "Ns late" after the name. | a slow sender (rare) |
| MessageLinkEmbeds | A message link in the chat you have open shows the linked message under it, also after switching to another chat and back. | a message link in chat |
| MessageLogger | When someone deletes or edits a message, the old text stays visible: a deleted one in red, an old version darker. **Delete style** Red overlay: the next deleted message has a red row and normal text. **Collapse deleted**: the next ones fold into "1 deleted message", then "2 deleted messages"; a click shows them. Right-click it: oncord ▸ "Message Edit History", "Toggle Deleted Highlight", "Clear Message History". Reply to a deleted one: a notice, nothing is sent. | someone deletes/edits |
| MessageButtonsAPI | Mouse on any message: plugins' buttons stand before Add Reaction, each with a tooltip. Discord's own still work. |  |
| MessageMenuAPI | Right-click any message: "oncord ▸" lists the message-menu entries of plugins that are on. |  |
| MoreQuickReactions | Restart. Hover a message: more quick reactions offered. Don't click one. |  |
| MusicRichPresence | Shows your scrobbles as your activity. | **acts**: changes presence |
| MutedServersActivityBadge | Restart. A muted server with people in voice/an event shows the badge. | a muted server with activity |
| MutualGroupDMs | Open the full profile of someone you share a group chat with: "Mutual Groups" above the note. Right-click them: oncord ▸ "Show Mutual Groups": a notice names them. |  |
| NewGuildSettings | Join a server: it is muted and a notice says so. Right-click a server: "Apply New Server Settings" asks, and only "Yes, Change ..." changes it. | **acts**: join a server, or the yes |
| NoAvatarDecorations | Avatars with decorations show without frames. | someone with a decoration |
| NoBlockedMessages | In a channel where a blocked person wrote, no "blocked message" rows. | a blocked person's messages |
| NoDisplayNameStyles | Names with styles (fonts/effects) show plain. | someone with a styled name |
| NoMaskedUrlPaste | Restart. Select text in the chat bar, paste a link: the link replaces it (no [text](link)). Clear the box. |  |
| NoMiddleClickPaste | Middle-click in the chat bar: nothing is pasted. | Linux |
| NoMosaic | A message with several pictures shows them stacked, not in a grid. | such a message |
| NoNameplates | Member list names show no nameplate pictures. | someone with a nameplate |
| NoPendingCount | Restart. The friend-request badge is gone. | a pending request |
| NoProfileThemes | Profiles show without theme colours/effects. | someone with a profile theme |
| NoReplyMention | Click Reply on someone's message in a server: the bar says "@ OFF", and a click on it says "@ ON". With "Shift pings" on, Shift+click Reply starts with "@ ON". Close it, don't send. |  |
| NoServerEmojis | Type `:` + letters: server emojis aren't suggested. Clear the box. |  |
| NoServerTags | Names show no server tags. | someone with a tag |
| NoSuperReactions | Checking needs a reaction. | **acts**: reacts |
| NotificationVolume | Set 20 %: Discord's sounds (e.g. mute/unmute yourself in voice) are quieter. Muting is local. | voice call |
| NoTrack | `ONCORD_DEBUG=1` log shows science/metrics requests blocked; nothing visible. |  |
| NoTypingAnimation | Restart. Typing dots don't move. | someone typing |
| NoTypingIndicators | "X is typing" never shows. | someone typing |
| NoUnblockToJump | Restart. Jump to a blocked person's message (search result): no unblock prompt. | a blocked person's message |
| OncordBadges | An oncord developer's profile shows the oncord badge. | a contributor's profile |
| Oneko | Move the mouse around the window: a small cat runs after it, sits, and falls asleep. Menus open over it. |  |
| OnePingPerDM | Someone sends you two DMs: only the first pings. | another person |
| OpenInApp | Click an open.spotify.com track link in chat: Spotify opens, not the browser. | Spotify (installed) |
| OverrideForumDefaults | A forum opens with your chosen layout/order, also one that didn't change since Discord's last start; switched off, it has its own back. | a forum channel |
| PauseInvitesForever | Right-click a server you manage: "Pause Invites Without End" is below Security Actions and asks in a notice. Without a yes nothing happens and the "Yes, ..." entry is gone after 30 s. The yes pauses, "Allow Invites Again" opens them. A server you don't manage has neither. | **acts** on the yes: changes a server |
| PermissionsViewer | In a server, click someone: "Permissions" below their roles; "+N more" shows the rest, "Show less" hides it. Right-click them: oncord ▸ "Copy Permissions"; paste locally: the permissions and the roles giving them. |  |
| petpet | Right-click a person: oncord ▸ "Make Petpet GIF": the GIF is made on this PC, nothing is sent. |  |
| PinDMs | Right-click a DM: oncord ▸ "Add to Important": within a second it's at the top, under that title. More below. | two DMs |
| PlainFolderIcon | Restart. Closed server folders show a plain folder. | a server folder |
| PlatformIndicators | Names in the member list, friends and DMs show device icons (desktop/mobile/web); so do authors' names in chat (Messages), not bots or oncord. |  |
| PreviewMessage | Type `**hi** @someone :smile:` in the chat bar: an eye shows left of the gift. Click it: your message shows in the chat with "Only you can see this", the text stays in the chat bar and you can type on. Clear the box: the eye goes. Also in a DM and a thread. |  |
| QuickCSS | Themes page, Single colours: pick a colour for Chat, "Reset All Colours". Edit CSS File, save: colours change within a second. |  |
| QuickMention | Mouse on a message: the @ button, the mention is in the chat bar. Clear it. No button where you may not write. |  |
| QuickReply | Ctrl+↑ in a channel: reply to the last message starts, more Ctrl+↑ go up; Ctrl+↓ walks back. Wait 5 s in between. Ctrl+Shift+↑: your newest message opens for editing. The same after scrolling and in another channel; in an empty channel nothing happens. Esc, don't send. |  |
| ReadAllNotifications | "Read All" under the Home button: a click says how many channels and the button turns into "Sure?" for 20 seconds, a second click clears their unread marks. Also: right-click a server: oncord ▸ "Mark All Servers as Read" says how many channels. "Yes, Mark ..." clears their unread marks. | **acts** on the yes: changes read state |
| RelationshipNotifier | Tells you when a friend removes you or you're removed from a server. | another person, or **acts**: leaves a server |
| ReplaceGoogleSearch | Choose another engine in its settings. Mark text in a message and right-click it: "Search with ..." is below "Search with Google" and opens the browser. oncord ▸ "Look Up on the Web" takes the whole message. |  |
| ReplyTimestamp | A reply shows when the replied-to message was sent. | a reply in chat |
| RevealSpoilers | Spoilers show already open. | a message with a spoiler |
| ReverseImageSearch | Right-click a picture: "Search for This Picture" ▸ lists the engines; each opens that picture there. With two pictures in a message, it's the one you clicked. | a message with a picture |
| ReviewDB | Click someone: "User Reviews" with "See Reviews" at the end of the small profile. Click it: the profile closes when you move the mouse and a window lists the reviews. Scroll, "Read More", Next, Previous, Escape. Right-click a person and a server: "View Reviews" is in the menu itself. "Write a Review" opens reviewdb.mantikafasi.dev in the browser. |  |
| RoleColorEverywhere | In their role's colour: a mention, people below a voice channel, "X is typing", the headings of roles in the member list, the names in View Reactions and in a poll's votes. Each has its switch. | people with a coloured role |
| SecretRingToneEnabler | Restart. An incoming call rings with the secret tone. | another person calls |
| SendTimestamps | Click the clock left of the gift in the chat bar: a window with this month opens. Pick a day, write `7 pm`, pick a format and click Insert: the timestamp is in the chat bar and you can go on writing. Also try Copy, Escape, Enter and the arrows. A time like `` `18:00` `` in backticks still arrives as a timestamp. | **acts**: sends |
| ServerInfo | Right-click a server: oncord ▸ "Server Info": a dialog with the main facts. It closes with X, Escape and a click beside it, and keys typed while it's open don't reach the message box. |  |
| ServerListIndicators | Under the Home button: "N online", with the setting also "N servers". The servers below move down; nothing is cut at 150 % zoom. |  |
| ShowConnections | Click someone with linked accounts: "Connections" at the end of the small profile; a click opens the page or copies the name. Right-click them: oncord ▸ "Show Connections": a notice names them. |  |
| ShowHiddenChannels | Restart. A server where you can't see everything lists the rest as "No Access"; a click only shows a notice. More below. | such a server |
| ShowHiddenThings | A red clock after the names of members who are timed out, in the member list; it goes when the timeout ends. In chat too, on their messages, unless ShowTimeoutDuration shows the time there. Right-click a server: oncord ▸ "Show Hidden Things"; a member: "Show Mod View". | someone timed out |
| ShowMeYourName | Names above messages show "username (nick)". | someone with a nickname |
| ShowTimeoutDuration | A timed-out person's name shows "until HH:MM". | someone timed out |
| SilentMessages | Click the bell left of the gift in the chat bar: it's white and crossed out, its tooltip says "Your next message is silent". The message you send arrives without a notification, and the bell is grey again. | **acts**: sends |
| SilentTyping | The keyboard in the chat bar is white and crossed out. Type without sending while another person watches: they don't see you typing. Click the keyboard, type more: now they do. Clear the box, click it again. | another person |
| SpotifyControls | Play something in Spotify: a player above your account with the cover, title, artist, album, progress and five buttons. Pressing a button controls Spotify (local playback, fine). Drag in the progress bar: the time follows, and the song goes on there when you let go. A click on the song, an artist or the album opens its page. | Spotify |
| SpotifyShareCommands | With Spotify playing, send `.track so good` somewhere: it arrives as `so good` and the track's link. | **acts**: sends |
| StickerPaste | With an empty chat bar, pick a sticker: nothing is sent, and it's above the chat bar with an x. The x takes it away. Pick one again, type something and press Enter: both are one message. Switch the plugin off: a sticker is sent right away again. | **acts**: sends |
| TextReplace | Write `brb => be right back` in its settings, then send `brb`: it arrives as `be right back`. | **acts**: sends |
| Translate | Mouse on a message: the button with two letters. The translation shows in grey under it, the button takes it away. Click the icon with two letters in the chat bar: it's white on a tile. Send `guten Morgen` in a server of your own: `good morning` arrives. Click it again: it goes out as written. | **acts**: sends |
| TypingIndicator | Someone types in a visible channel: `name •••`, gone ~10 s after. Same-named channels in two servers: only the right one. | another person types |
| TypingTweaks | With 4+ people typing in the open chat: "**A**, **B**, and **N others** are typing...", names in bold. | 4+ people typing |
| Unindent | An indented code block in chat shows without the extra indent (incoming). | a code block |
| UnlockedAvatarZoom | Restart. The avatar crop dialog zooms further. Cancel it, don't save. |  |
| UnsuppressEmbeds | Right-click your own message with a link preview: "Hide / Show Link Previews" is in the menu itself and edits it. On someone else's it's under oncord ▸. | **acts**: edits a message |
| UserMessagesPronouns | Names in chat show pronouns. | someone with pronouns |
| UserVoiceShow | In the member list, a speaker after the names of people in voice, a crossed-out microphone or headphones if they are muted or deafened; it changes when they do. Open the full profile of one of them: "In Voice" above the note, gone when they leave. Right-click a person: oncord ▸ "Find Voice Channel": a notice names it. | someone in voice |
| USRBG | Restart. A profile with a USRBG banner shows it. | a USRBG user |
| ValidReply | A reply to an old message shows the original, not "could not be loaded", also in a new reply that comes in while you look, and the first time it's in search results (`has:sticker`) or pins. | such a reply |
| ValidUser | Rest the mouse on a message with an unknown mention: the name appears. With two of them: move away and back for the second. | such a mention |
| VcNarrator | Join a voice channel: your join is spoken; others joining too, one after the other. Leave while it talks: it stops and only says that you left. Windows and macOS use their own voice and no window flashes up. On Linux without a speech program: a notice names espeak-ng. In its settings Show Voices lists this computer's voices; choose one and click Join beside Test: you hear it. | voice call, sound |
| ViewIcons | Right-click a person: oncord ▸ "Show Avatar"; a server: "Show Server Icon"; a group chat: "Show Group Icon". Each is a dialog with the picture; "Open Original" opens it in the browser. |  |
| ViewRaw | Mouse on a message: the <> button. A message only you see has the data as a file; open it large, then dismiss it. Right-click a person, server or role: oncord ▸ "Copy Raw Data". |  |
| VoiceChatDoubleClick | Single-click a voice channel: nothing; double-click: you join. | voice channel |
| VoiceDownload | Mouse on a voice message: the download button, the audio opens in the browser. | a voice message |
| VoiceMessages | Click the + in the chat bar (with BetterUploadButton: Shift-click): "Send Voice Message" is last, and missing in a channel where you may not. If Discord's "Record Voice Message" is there, ours is "Send Sound File" below it, and a click opens the system's window too. Record: a red dot, bars that move with your voice, the time. Stop, Listen: you hear it. A click beside the window while recording, and before you sent it: nothing. Escape while recording: the window is gone and the system shows the microphone as free. Record, minimize Discord, wait 5 s: it stopped. macOS asks for the microphone the first time. Send in a DM with yourself in it: it plays there and on a phone, with bars and the right length. Choose File with an mp3, wav, flac, m4a and an Ogg Opus file (VoiceDownload saves one): its name and length, Listen, and nothing is sent before Send. Cancel while a long file opens, and close the window while the system's is open: nothing comes later. A text file named .mp3 gets a red line. No `voice-message-*.tmp` or `voice-file-*` is left in `~/.config/oncord`. | **acts**: sends a message |
| VolumeBooster | Restart. In a call, right-click someone and set User Volume to 200 %, then 400 %: clearly louder. Close and open the menu: still 400 %. Rejoin: still loud. The same with a stream's volume. Wait a few seconds after a change: `oncord.log` says the volume stays on this PC and Discord gets 200%, and the menu still says 400 %, also after a restart. | voice call with someone, a stream with sound |
| WhoReacted | Reactions show the reactors' faces right away, also on a message shown right after a restart. Somebody reacting adds their face, or 1 to the number after the fifth. A click on a face opens that profile and leaves the reaction as it was, also right after scrolling and at another zoom. A click on the emoji or the number still reacts. | a message with reactions |
| XSOverlay | With XSOverlay running, notifications appear in VR. | XSOverlay (VR) |

## Right-click menus

With ViewIcons, BiggerStreamPreview, CopyUserURLs, ShowHiddenThings, ExpressionManager, CopyEmojiMarkdown and ImageFilename on:

1. Right-click a member: below Phoenix's rows there's a line and one "oncord ▸" row, with the entries of the plugins that are
   on. The same from a name or avatar in chat, someone in voice, and a DM.
2. Click a few: the right person's avatar opens, the right link is copied. `oncord.log` says which plugin, person and server.
3. Entries show only where they make sense: "Open Stream Picture" while someone streams, "Show Profile Banner" unless they
   have none, "Copy Emoji Codes" on messages with a custom emoji, "Show Picture Names" on ones with a picture.
4. Right-click a server icon: the same line and row. Phoenix's own rows and submenus still work.
5. Switch a plugin off: its entry is gone from the next menu. With all of them off there is no "oncord" row.
   "Copy Profile Link" and "Open Stream Picture" stand right above "oncord ▸", not in it.
6. With BetterRoleContext and BetterRoleDot on, right-click a role mention, and a role in a profile: "Copy Role Colour" is
   there once, and "Open Role Icon" only for a role with an icon.
7. Open and close each menu a few dozen times: no crash.

## QuickMention and BetterUploadButton

1. Right-click someone's message → "Mention", and move the mouse: `@name` is in the chat bar with the caret after it.
2. Do that and leave the channel within a second: nothing is typed anywhere else later.
3. Click the chat bar's "+": the file picker opens. Pick a file: it's attached, not sent. Cancel it: the chat still works.
4. Shift+click "+" opens Phoenix's menu, and so does a click with the plugin off.

## TypingIndicator

1. Someone types in a channel you can see but haven't open: within half a second it reads `name •••`. The dots go when the
   message arrives, or about 10 seconds after they stop.
2. The same in a thread, a forum and a voice channel. A name too long for its row has the dots in front.
3. Only that channel gets dots, not one with the same name in another server.
4. Scroll, fold categories and switch servers meanwhile: the right rows have dots.
5. No dots for a muted channel or a blocked person (with those settings off), and none once the plugin is off.

## PinDMs

Nothing here is sent to Discord.

1. Right-click a DM in the middle of the list: oncord ▸ "Add to Important". Within a second it's first, under that title, and
   the next one is under "Other". Add another to "Calm".
2. Scroll to the end and back, click DMs everywhere and use Alt+↑ and Alt+↓: the one that opens is the one that's marked.
   No rows overlap.
3. Write `Important #f23f43, Quiet` in the settings: the first title is red, "Calm" is "Quiet" and keeps its DM.
4. Discord's own Pin DM on one in no group: it's at the top of "Other".
5. The same with a group chat. In a group, its menu has "Remove from DM Group", which puts it back.
6. "Add to New DM Group": a notice names "Group 1". Rename it in the settings: it keeps its DM. With 8 groups the entry is
   gone.
7. Restart Discord: the groups are there at once. Switch the plugin off: the list is Discord's again.

## ShowHiddenChannels

So far only checked against a made-up server, and never run on macOS. With `ONCORD_DEBUG=1` the log (Windows: `dll.log`) says "ShowHiddenChannels:
hooked the channel list". Watch `oncord.log` for "a hidden channel, not sent".

1. Switch it on, restart, open a server where some channels are hidden from you. They are in the list, in their
   category, as "No Access" with the right icon. Categories with only hidden channels are there too.
2. Click a hidden text channel, then a hidden voice channel (once and twice). The open channel stays open, you join
   nothing, and a notice says what is known.
3. Hover a few hidden rows, right-click one, "Mark as Read", "Mute". Nothing about its id leaves (`ONCORD_DEBUG=1` logs
   each request as REQ; those with "not sent" after them stayed here).
4. Alt+↓ through the list: only channels you can open. Quick switcher: no "No Access" entries.
5. The server's unread dot and the "new unreads" bars are as with the plugin off.
6. Collapse a category that has hidden channels; "Hide Muted Channels" in the server's menu: no crash.
7. Right-click the server: oncord ▸ "Hidden Channels": the notice's numbers match the list.
8. On your own server with a test account: give it access to a listed channel. It gets its name and opens at once.
9. Switch it off, restart: the list is Discord's own again.

## FakeNitro

You need an account without Nitro, a test server where you may post links, and a second server with a still emoji, an
animated one and a sticker. From step 4 on, everything **sends**.

1. Off: the other server's emojis and all animated ones are locked in the picker.
2. On, without a restart: open the picker again and pick one. The chat bar shows it, and it's suggested after `:`.
3. Reactions and the custom status are still locked. The other server's stickers aren't, except Lottie ones.
4. One emoji and nothing else: a small picture arrives, no address.
5. "hi" with a still and an animated emoji of the other server and one of this server: two links with the emojis' names, the
   real emoji, and two pictures below. Look from a second account too.
6. The same inside backticks: it arrives as typed.
7. Edit that message and add an emoji, then reply to it with one: links again.
8. A sticker of the other server: its picture arrives.
9. In a channel where you may not embed links: a notice says that nothing was replaced.
10. In a server without external emojis they stay locked. In a DM and in a new forum post they work.
11. Off again: locked after opening the picker again. With a Nitro account a real emoji arrives.

## Your own plugins

Take the example in [writing-plugins.md](../docs/writing-plugins.md#your-first-plugin). Step 4 **sends**.

1. Settings ▸ oncord ▸ Plugins: "Open Plugins Folder" opens the folder, also if there was none.
2. Put the example in it. After about two seconds it's under "Your plugins", without a switch, below a yellow card.
3. "I Understand": the card goes, the plugin has a switch and is off.
4. On: `(shrug)` arrives as a shrug, and "Show ID" is in a message's oncord menu, without a restart.
5. Take a colon out of the file and save: a notice and the plugin's card name the line. Discord and the other plugins work on.
   Put it back: "Loaded again".
6. Update or reinstall oncord: the plugin is still there and still on.
