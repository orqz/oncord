# Plugins

Switch a plugin in **Settings → oncord → Plugins**. Its own settings are behind the cog next to its switch. Some plugins also add
entries to Discord's right-click menus, under **oncord ▸**. Plugins start off, except the few marked "on by default".

A plugin marked **RISKY** has a risk of its own, and the mark says which. oncord asks you once before you switch it on there, and it
stays off until you say yes. If it's already on, it stays on. In `settings.json` it goes on without the question.
A backup can't switch it on: it stays off after a restore, and oncord says so.

**Copy Plugins List** at the top of that page copies your versions, your system and which plugins are on, for a bug report.

You can write plugins yourself and test them on a normal install: [writing-plugins.md](writing-plugins.md#your-first-plugin).

A plugin that is only about looks never changes your name, avatar or profile for other people.

Most are ports of [Vencord](https://github.com/Vendicated/Vencord) plugins, rewritten for Phoenix. A few
ideas are from [Equicord](https://github.com/Equicord/Equicord). The third column links to the original. What differs is in [vencord-plugins.md](vencord-plugins.md).

In the notes, "native" means that it needs oncord's native part, which works on x86-64 Windows and Linux and on Apple silicon Macs.
"Restart" means that it takes effect when Discord starts again.

## Chat
<!-- gen:chat -->
| Plugin | What it does | Original | Notes |
|---|---|---|---|
| **AddAttachments** | Adds files to a message you've already sent | [addAttachments](https://github.com/Vendicated/Vencord/tree/main/src/plugins/addAttachments) | native |
| **BetterGifAltText** | Describes GIFs by their name or tags instead of the word GIF. Screen readers read it out, nothing changes on screen | [betterGifAltText](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterGifAltText) |  |
| **BetterGifPicker** | Opens the GIF picker on your favourites | [betterGifPicker](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterGifPicker) | native |
| **BetterSearch** | Adds hidden search filters, such as repliedToUserId and mentionEveryone. Type them into Discord's search | [betterSearch](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterSearch) |  |
| **BetterUploadButton** | Opens the file picker when you click the plus button in the chat bar | [betterUploadButton](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterUploadButton) | native |
| **CharacterCounter** | Counts the characters of your message in the chat bar | [characterCounter](https://github.com/Vendicated/Vencord/tree/main/src/plugins/characterCounter) | native |
| **ClipUpload** | ⚠ **RISKY:** Tells Discord your video was recorded with its Clips feature, which isn't true. Sends a video file from your PC as a Discord clip. In the chat bar's "+": Send Video as Clip | [Equicord's](https://github.com/Equicord/Equicord/tree/main/src/equicordplugins/clipUpload.desktop) | native |
| **CopyEmojiMarkdown** | Copies the text code of an emoji. Right-click the emoji itself in chat | [copyEmojiMarkdown](https://github.com/Vendicated/Vencord/tree/main/src/plugins/copyEmojiMarkdown) |  |
| **CustomCommands** | Adds your own / commands, which send a saved message | [customCommands](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customCommands) | first add your messages in its settings |
| **Dearrow** | Replaces YouTube titles and thumbnails, and sends the video IDs to DeArrow | [dearrow](https://github.com/Vendicated/Vencord/tree/main/src/plugins/dearrow) |  |
| **FakeNitro** | ⚠ **RISKY:** Gets round a limit that Discord sells Nitro for. Sends emojis and stickers you'd need Nitro for as links to their pictures | [fakeNitro](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fakeNitro) | native |
| **FavoriteEmojiFirst** | Puts your favourite emojis first in the suggestions | [favEmojiFirst](https://github.com/Vendicated/Vencord/tree/main/src/plugins/favEmojiFirst) | native |
| **FullSearchContext** | Adds the plugins' message menu entries to search results' menus too | [fullSearchContext](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fullSearchContext) | native, first switch on a plugin that adds to message menus |
| **GifPaste** | Puts the GIF you pick in the chat bar instead of sending it | [gifPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/gifPaste) | native |
| **GifProviderSwitcher** | Fills the GIF picker from Giphy with your own API key | [gifProviderSwitcher](https://github.com/Vendicated/Vencord/tree/main/src/plugins/gifProviderSwitcher) | first add your API key in its settings |
| **GreetStickerPicker** | Lets you pick the sticker that welcomes someone. Right-click a welcome message, then Greet | [greetStickerPicker](https://github.com/Vendicated/Vencord/tree/main/src/plugins/greetStickerPicker) |  |
| **HideMedia** | Hides the pictures, files and embeds of any message you choose | [hideAttachments](https://github.com/Vendicated/Vencord/tree/main/src/plugins/hideAttachments) | native |
| **ILoveSpam** | Shows messages that Discord hides as likely spam | [iLoveSpam](https://github.com/Vendicated/Vencord/tree/main/src/plugins/iLoveSpam) |  |
| **ImageFilename** | Shows the file names of a message's pictures in a tooltip | [imageFilename](https://github.com/Vendicated/Vencord/tree/main/src/plugins/imageFilename) |  |
| **ImageLink** | Keeps the link of a picture visible when it's the whole message | [imageLink](https://github.com/Vendicated/Vencord/tree/main/src/plugins/imageLink) | native, restart |
| **ImageZoom** | Shows a lens while you hold the mouse button on an open picture. The mouse wheel gets closer, with Shift the lens grows | [imageZoom](https://github.com/Vendicated/Vencord/tree/main/src/plugins/imageZoom) | native, restart |
| **JumpToTop** | Adds a button at the top of a channel that jumps to its first message | [jumpToTop](https://github.com/Vendicated/Vencord/tree/main/src/plugins/jumpToTop) | native |
| **KeywordNotify** | Tells you about your keywords, and about messages from people you pick |  | first add your keywords or people in its settings |
| **MentionAvatars** | Shows avatars and role icons in mentions | [mentionAvatars](https://github.com/Vendicated/Vencord/tree/main/src/plugins/mentionAvatars) | native |
| **MessageClickActions** | Starts an edit or a reply when you double click a message | [messageClickActions](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageClickActions) | native |
| **MessageLatency** | Shows which messages took long to arrive | [messageLatency](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLatency) | native |
| **MessageLinkEmbeds** | ⚠ **RISKY:** Fetches linked messages by itself, which the normal app only does when you click. Shows the message behind a message link | [messageLinkEmbeds](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLinkEmbeds) |  |
| **MessageLogger** | ⚠ **RISKY:** Keeps what other people deleted or changed, which Discord removes for everyone. Keeps deleted messages and the earlier text of edited ones | [messageLogger](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLogger) | native |
| **MoreQuickReactions** | Offers more quick reactions when you point at a message | [moreQuickReactions](https://github.com/Vendicated/Vencord/tree/main/src/plugins/moreQuickReactions) | native, restart |
| **NoBlockedMessages** | Removes every trace of blocked people's messages | [noBlockedMessages](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noBlockedMessages) |  |
| **NoMaskedUrlPaste** | Pastes a link as it is, even over selected text | [noMaskedUrlPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noMaskedUrlPaste) | native, restart |
| **NoMiddleClickPaste** | Stops the middle mouse button from pasting | [noMiddleClickPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noMiddleClickPaste) | native, Linux only |
| **NoMosaic** | Shows pictures one below another instead of in a grid | [noMosaic](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noMosaic) | native |
| **NoReplyMention** | Starts your replies with the ping off, which you can switch on in the reply bar | [noReplyMention](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noReplyMention) | native |
| **NoServerEmojis** | Leaves custom emojis out of the suggestions while you type | [noServerEmojis](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noServerEmojis) | native |
| **NoSuperReactions** | Turns the super reactions you add into normal ones | [superReactionTweaks](https://github.com/Vendicated/Vencord/tree/main/src/plugins/superReactionTweaks) |  |
| **NoTypingIndicators** | Hides who is typing |  |  |
| **NoUnblockToJump** | Jumps to messages of blocked people without asking to unblock them | [noUnblockToJump](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noUnblockToJump) | native, restart |
| **OnePingPerDM** | Pings once per DM until you read it | [onePingPerDM](https://github.com/Vendicated/Vencord/tree/main/src/plugins/onePingPerDM) |  |
| **petpet** | Makes a GIF of a hand petting someone's avatar or any picture. Type /petpet, or right-click a person, then oncord | [petpet](https://github.com/Vendicated/Vencord/tree/main/src/plugins/petpet) |  |
| **PinDMs** | Sorts DMs into groups with a title, at the top of the DM list. Right-click a DM, a group chat or an empty spot in the DM list | [pinDms](https://github.com/Vendicated/Vencord/tree/main/src/plugins/pinDms) | native |
| **PreviewMessage** | Shows you your message as it will look, before you send it. Type something, then click the eye in the chat bar | [previewMessage](https://github.com/Vendicated/Vencord/tree/main/src/plugins/previewMessage) | native |
| **QuickMention** | Starts a mention of a message's author with a button on it | [quickMention](https://github.com/Vendicated/Vencord/tree/main/src/plugins/quickMention) | native |
| **QuickReply** | Starts replies and edits from the keyboard. Press Ctrl and Up to reply, and Shift with them to edit | [quickReply](https://github.com/Vendicated/Vencord/tree/main/src/plugins/quickReply) | native |
| **ReplyTimestamp** | Shows when the message being replied to was sent | [replyTimestamp](https://github.com/Vendicated/Vencord/tree/main/src/plugins/replyTimestamp) | native |
| **RevealSpoilers** | Shows other people's messages with their spoilers already open | [revealAllSpoilers](https://github.com/Vendicated/Vencord/tree/main/src/plugins/revealAllSpoilers) |  |
| **SendTimestamps** | Turns times you write into timestamps for everyone's time zone | [sendTimestamps](https://github.com/Vendicated/Vencord/tree/main/src/plugins/sendTimestamps) | native |
| **SilenceUsers** | Stops mentions by people you choose from pinging you in servers on this PC | [Equicord's](https://github.com/Equicord/Equicord/tree/main/src/equicordplugins/silenceUsers) | first right-click a person and pick Silence under oncord |
| **SilentMessages** | Sends your next message without a notification | [silentMessageToggle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/silentMessageToggle) | native, first click the bell in the chat bar |
| **SpotifyShareCommands** | Shares the song you're playing with /track, /album and /artist | [spotifyShareCommands](https://github.com/Vendicated/Vencord/tree/main/src/plugins/spotifyShareCommands) | first connect Spotify to your Discord account |
| **StickerPaste** | Puts the sticker you pick in the chat bar instead of sending it | [stickerPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/stickerPaste) | native |
| **TextReplace** | Replaces words in the messages you send by your own rules | [textReplace](https://github.com/Vendicated/Vencord/tree/main/src/plugins/textReplace) | first write your rules in its settings |
| **Translate** | Translates messages with Google Translate, and your own before you send them | [translate](https://github.com/Vendicated/Vencord/tree/main/src/plugins/translate) | native |
| **TypingIndicator** | Shows dots on the channels where someone is typing | [typingIndicator](https://github.com/Vendicated/Vencord/tree/main/src/plugins/typingIndicator) | native |
| **TypingTweaks** | Names the people who are typing instead of saying several are | [typingTweaks](https://github.com/Vendicated/Vencord/tree/main/src/plugins/typingTweaks) | native |
| **Unindent** | Removes needless indentation from code blocks | [unindent](https://github.com/Vendicated/Vencord/tree/main/src/plugins/unindent) |  |
| **UnsuppressEmbeds** | Hides the link previews of a message, or brings them back. Right-click one of your messages that has a link preview | [unsuppressEmbeds](https://github.com/Vendicated/Vencord/tree/main/src/plugins/unsuppressEmbeds) |  |
| **UserMessagesPronouns** | Shows people's pronouns next to their name | [userMessagesPronouns](https://github.com/Vendicated/Vencord/tree/main/src/plugins/userMessagesPronouns) | native |
| **ValidReply** | Fills in replies that Discord shows without their message | [validReply](https://github.com/Vendicated/Vencord/tree/main/src/plugins/validReply) |  |
| **ValidUser** | Shows real names in unknown mentions when the mouse rests on the message | [validUser](https://github.com/Vendicated/Vencord/tree/main/src/plugins/validUser) |  |
| **WhoReacted** | ⚠ **RISKY:** Sends Discord requests by itself while you scroll, which the normal app doesn't do. Shows the avatars of people who reacted, inside each reaction | [whoReacted](https://github.com/Vendicated/Vencord/tree/main/src/plugins/whoReacted) | native |
<!-- /gen -->

## Appearance
<!-- gen:appearance -->
| Plugin | What it does | Original | Notes |
|---|---|---|---|
| **AlwaysAnimate** | Plays animated emojis, GIFs and stickers whatever Discord's own settings say | [alwaysAnimate](https://github.com/Vendicated/Vencord/tree/main/src/plugins/alwaysAnimate) | native, restart |
| **ClientTheme** | Tints Discord's backgrounds with a colour you pick. Drawn instead of a Nitro theme, if you have one on | [clientTheme](https://github.com/Vendicated/Vencord/tree/main/src/plugins/clientTheme) | native, first pick a colour in its settings |
| **ColorSighted** | Turns status dots back into plain coloured circles | [colorSighted](https://github.com/Vendicated/Vencord/tree/main/src/plugins/colorSighted) | native, restart |
| **CursorBuddy** | Adds a small cat or your own picture that follows your mouse | [Equicord's](https://github.com/Equicord/Equicord/tree/main/src/equicordplugins/cursorBuddy) | native |
| **DontRoundMyTimestamps** | Counts only whole units in relative times, so 7.6 years is 7 and not 8 | [dontRoundMyTimestamps](https://github.com/Vendicated/Vencord/tree/main/src/plugins/dontRoundMyTimestamps) | native, restart |
| **HideActivities** | Hides what other people are playing or listening to |  |  |
| **IrcColors** | Gives everyone a name colour of their own, in chat and the member list | [ircColors](https://github.com/Vendicated/Vencord/tree/main/src/plugins/ircColors) | native |
| **LoadingQuotes** | Shows oncord's own lines, or yours, while Discord connects. You only see them when connecting takes a while | [loadingQuotes](https://github.com/Vendicated/Vencord/tree/main/src/plugins/loadingQuotes) | native |
| **NoAvatarDecorations** | Hides the frames around other people's avatars |  |  |
| **NoDisplayNameStyles** | Shows other people's names in plain text |  |  |
| **NoNameplates** | Hides the pictures behind other people's names in the lists |  |  |
| **NoPendingCount** | Removes the badges for waiting friend and message requests | [noPendingCount](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noPendingCount) | native, restart |
| **NoServerTags** | Hides the server tags next to other people's names |  | native |
| **NoTypingAnimation** | Stops the typing dots from moving, which saves some CPU | [noTypingAnimation](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noTypingAnimation) | native, restart |
| **Oneko** | Adds a small cat that follows your mouse around the window | [oneko](https://github.com/Vendicated/Vencord/tree/main/src/plugins/oneko) | native |
| **PlainFolderIcon** | Shows closed server folders as a plain folder | [plainFolderIcon](https://github.com/Vendicated/Vencord/tree/main/src/plugins/plainFolderIcon) | native, restart |
| **QuickCSS** | Recolours Discord with colours you pick or a CSS file |  | native, first pick colours on the Themes page |
| **RoleColorEverywhere** | Gives names their role's colour in voice, typing, lists and mentions | [roleColorEverywhere](https://github.com/Vendicated/Vencord/tree/main/src/plugins/roleColorEverywhere) | native |
| **ShowMeYourName** | Shows other people's usernames next to nicknames or in place of them | [showMeYourName](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showMeYourName) | native |
<!-- /gen -->

## Privacy
<!-- gen:privacy -->
| Plugin | What it does | Original | Notes |
|---|---|---|---|
| **AnonymiseFileNames** | Gives the files you upload random names | [anonymiseFileNames](https://github.com/Vendicated/Vencord/tree/main/src/plugins/anonymiseFileNames) | native |
| **BetterSessions** | Tells you when a new device logs in to your account, and gives devices a name | [betterSessions](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterSessions) |  |
| **BlurNSFW** | Blurs pictures others upload in age-restricted channels, not link previews | [blurNsfw](https://github.com/Vendicated/Vencord/tree/main/src/plugins/blurNsfw) |  |
| **ClearURLs** | Removes tracking from the links you send | [clearURLs](https://github.com/Vendicated/Vencord/tree/main/src/plugins/clearURLs) |  |
| **GameActivityToggle** | Switches your game activity on and off, but only in Discord on this PC | [gameActivityToggle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/gameActivityToggle) | native |
| **IgnoreActivities** | Keeps the games and activities you choose off your profile | [ignoreActivities](https://github.com/Vendicated/Vencord/tree/main/src/plugins/ignoreActivities) | first choose what to hide in its settings |
| **NoTrack** | ⚠ **RISKY:** Blocks usage data that Discord's app always sends, so Discord could notice it's missing. Keeps usage data from reaching Discord | [noTrack](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_core/noTrack.ts) | on by default |
| **OneAccountOnline** | Shows your other accounts as offline until you switch to them |  |  |
| **SilentTyping** | Hides from others that you're typing | [silentTyping](https://github.com/Vendicated/Vencord/tree/main/src/plugins/silentTyping) | native |
| **StreamerModeOnStream** | Hides your private details with Streamer Mode while you share your screen. Discord's Appearance settings say what Streamer Mode hides | [streamerModeOnStream](https://github.com/Vendicated/Vencord/tree/main/src/plugins/streamerModeOnStream) | native |
<!-- /gen -->

## Voice
<!-- gen:voice -->
| Plugin | What it does | Original | Notes |
|---|---|---|---|
| **BiggerStreamPreview** | Opens a stream's preview picture at full size. Right-click someone who is streaming | [biggerStreamPreview](https://github.com/Vendicated/Vencord/tree/main/src/plugins/biggerStreamPreview) |  |
| **CallTimer** | Shows how long you've been in the current call | [callTimer](https://github.com/Vendicated/Vencord/tree/main/src/plugins/callTimer) | native |
| **DisableCallIdle** | ⚠ **RISKY:** Gets round the limits Discord has for quiet calls. Keeps you in quiet calls that Discord would end or move you out of | [disableCallIdle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/disableCallIdle) | native |
| **SecretRingToneEnabler** | Rings with Discord's rare secret ringtone on every call | [secretRingTone](https://github.com/Vendicated/Vencord/tree/main/src/plugins/secretRingTone) | native, restart |
| **UserVoiceShow** | Shows who is in voice, and in which channel | [userVoiceShow](https://github.com/Vendicated/Vencord/tree/main/src/plugins/userVoiceShow) | native |
| **VcNarrator** | Reads out who joins, leaves or moves in your voice channel. On Linux it needs spd-say or the free program espeak-ng | [vcNarrator](https://github.com/Vendicated/Vencord/tree/main/src/plugins/vcNarrator) |  |
| **VoiceChatDoubleClick** | Waits for a double click before joining a voice channel | [vcDoubleClick](https://github.com/Vendicated/Vencord/tree/main/src/plugins/vcDoubleClick) | native |
| **VoiceDownload** | Downloads voice messages as audio files | [voiceDownload](https://github.com/Vendicated/Vencord/tree/main/src/plugins/voiceDownload) |  |
| **VoiceMessages** | Records a voice message, or sends a sound file like an mp3 as one. In the chat bar's "+": Send Voice Message or Send Sound File | [voiceMessages](https://github.com/Vendicated/Vencord/tree/main/src/plugins/voiceMessages) | native |
| **VolumeBooster** | Raises the volume of people and streams past 200% | [volumeBooster](https://github.com/Vendicated/Vencord/tree/main/src/plugins/volumeBooster) | native, restart |
<!-- /gen -->

## Servers & Members
<!-- gen:servers_members -->
| Plugin | What it does | Original | Notes |
|---|---|---|---|
| **BetterFolders** | Opens server folders in their own bar beside the server list, one at a time | [betterFolders](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterFolders) | native |
| **BetterRoleContext** | Adds copying a role's colour and opening its icon to the role menu. Right-click a role in a profile | [betterRoleContext](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterRoleContext) | native |
| **BetterRoleDot** | Copies a role's colour as hex, RGB or HSL when you click its dot | [betterRoleDot](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterRoleDot) | native |
| **ExpressionManager** | Copies custom emojis and stickers into your servers, after asking you. Right-click the emoji or the sticker itself in chat | [expressionManager](https://github.com/Vendicated/Vencord/tree/main/src/plugins/expressionManager) |  |
| **ForceOwnerCrown** | Shows the crown of the server owner even in big servers | [forceOwnerCrown](https://github.com/Vendicated/Vencord/tree/main/src/plugins/forceOwnerCrown) | native |
| **FriendInvites** | Makes, lists and cancels links that add you as a friend. Type /create friend invite, or right-click yourself | [friendInvites](https://github.com/Vendicated/Vencord/tree/main/src/plugins/friendInvites) | native |
| **MemberCount** | Counts a server's members, in total and online, above the member list | [memberCount](https://github.com/Vendicated/Vencord/tree/main/src/plugins/memberCount) | native |
| **MutedServersActivityBadge** | Shows the voice and event badges of muted servers too | [mutedServersActivityBadge](https://github.com/Vendicated/Vencord/tree/main/src/plugins/mutedServersActivityBadge) | native, restart |
| **NewGuildSettings** | Mutes every server you join, which is saved on your account. Join a server, or right-click one you're in | [newGuildSettings](https://github.com/Vendicated/Vencord/tree/main/src/plugins/newGuildSettings) |  |
| **NoOnboardingDelay** | Shows a new server's questions at once, without 3 seconds of welcome | [noOnboardingDelay](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noOnboardingDelay) | native, restart |
| **OverrideForumDefaults** | Opens forum channels with the layout and order you prefer | [overrideForumDefaults](https://github.com/Vendicated/Vencord/tree/main/src/plugins/overrideForumDefaults) |  |
| **PauseInvitesForever** | Pauses a server's invites until you turn them back on, after asking you. Right-click a server you manage | [pauseInvitesForever](https://github.com/Vendicated/Vencord/tree/main/src/plugins/pauseInvitesForever) |  |
| **PermissionsViewer** | Shows the permissions of people, roles and channels. Open a profile, a person's or server's menu, or /permissions | [permissionsViewer](https://github.com/Vendicated/Vencord/tree/main/src/plugins/permissionsViewer) | native |
| **ReadAllNotifications** | Marks what is unread in all your servers as read, after asking you | [readAllNotificationsButton](https://github.com/Vendicated/Vencord/tree/main/src/plugins/readAllNotificationsButton) | native |
| **RelationshipNotifier** | Tells you when you lose a friend, group or server | [relationshipNotifier](https://github.com/Vendicated/Vencord/tree/main/src/plugins/relationshipNotifier) |  |
| **ServerInfo** | Shows the owner, age, members and boosts of a server. Right-click the server, then oncord | [serverInfo](https://github.com/Vendicated/Vencord/tree/main/src/plugins/serverInfo) | native |
| **ServerListIndicators** | Shows how many friends are online and how many servers you're in | [serverListIndicators](https://github.com/Vendicated/Vencord/tree/main/src/plugins/serverListIndicators) | native |
| **ShowHiddenChannels** | ⚠ **RISKY:** Shows channels that Discord hides from you. Lists the channels you can't open, and who can if Discord says so | [showHiddenChannels](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showHiddenChannels) | native, restart |
| **ShowHiddenThings** | ⚠ **RISKY:** Shows details that Discord only shows to moderators. Shows timeouts, paused invites and what moderators see about a member | [showHiddenThings](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showHiddenThings) | native |
| **ShowTimeoutDuration** | Shows when someone's timeout ends, next to their name | [showTimeoutDuration](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showTimeoutDuration) | native |
<!-- /gen -->

## Profiles
<!-- gen:profiles -->
| Plugin | What it does | Original | Notes |
|---|---|---|---|
| **AccountPanelServerProfile** | Opens your profile in the open server when you right-click your account. Open a server, then right-click your avatar at the bottom left | [accountPanelServerProfile](https://github.com/Vendicated/Vencord/tree/main/src/plugins/accountPanelServerProfile) | native |
| **AlwaysExpandRoles** | Opens profiles with the full list of roles | [alwaysExpandRoles](https://github.com/Vendicated/Vencord/tree/main/src/plugins/alwaysExpandRoles) | native, restart |
| **CopyUserURLs** | Copies the link to someone's profile. Right-click a person | [copyUserURLs](https://github.com/Vendicated/Vencord/tree/main/src/plugins/copyUserURLs) |  |
| **CustomRPC** | ⚠ **RISKY:** Tells Discord you're doing something that you made up. Shows an activity of your own making on your profile | [customRPC](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customRPC) | first give the activity a name in its settings |
| **Decor** | ⚠ **RISKY:** Sends the IDs of people you see to Decor, which isn't part of Discord. Shows the avatar decorations people made with Decor | [decor](https://github.com/Vendicated/Vencord/tree/main/src/plugins/decor) |  |
| **EditUsers** | Gives other people a name, picture and colour that only you see. Right-click a person, then oncord | [editUsers](https://github.com/Vendicated/Vencord/tree/main/src/plugins/editUsers) | native |
| **FakeProfileThemes** | Shows the theme colours other people hide in their bio, without Nitro | [fakeProfileThemes](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fakeProfileThemes) |  |
| **MusicRichPresence** | Shows the music you play or scrobble as your activity | [musicRichPresence](https://github.com/Vendicated/Vencord/tree/main/src/plugins/musicRichPresence) | made by Monari |
| **MutualGroupDMs** | Lists the group chats you share with someone | [mutualGroupDMs](https://github.com/Vendicated/Vencord/tree/main/src/plugins/mutualGroupDMs) | native |
| **NoProfileThemes** | Hides the colours and effects of other people's profiles | [noProfileThemes](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noProfileThemes) |  |
| **OncordBadges** | Shows the badges of oncord's developers and contributors | [BadgeAPI](https://github.com/Vendicated/Vencord/tree/main/src/plugins/_api/badges) | on by default |
| **PlatformIndicators** | Shows which devices people are online on | [platformIndicators](https://github.com/Vendicated/Vencord/tree/main/src/plugins/platformIndicators) | native |
| **ReviewDB** | Shows reviews from ReviewDB, which gets the ID of whoever you look up. Click See Reviews in someone's profile | [reviewDB](https://github.com/Vendicated/Vencord/tree/main/src/plugins/reviewDB) | native |
| **ShowConnections** | Shows the accounts someone linked to their profile | [showConnections](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showConnections) | native |
| **Streaks** | Shows on profiles how many days in a row you both wrote in your DM. It only counts messages that Discord loads while it's on | [Equicord's](https://github.com/Equicord/Equicord/tree/main/src/equicordplugins/streaks) |  |
| **UnlockedAvatarZoom** | Lets you zoom in further when you crop an avatar | [unlockedAvatarZoom](https://github.com/Vendicated/Vencord/tree/main/src/plugins/unlockedAvatarZoom) | native, restart |
| **USRBG** | Shows free profile banners from the USRBG project | [usrbg](https://github.com/Vendicated/Vencord/tree/main/src/plugins/usrbg) | restart |
| **ViewIcons** | Shows avatars, banners and icons big. Right-click a person, server or message, then oncord | [viewIcons](https://github.com/Vendicated/Vencord/tree/main/src/plugins/viewIcons) | native |
<!-- /gen -->

## Utility
<!-- gen:utility -->
| Plugin | What it does | Original | Notes |
|---|---|---|---|
| **AlwaysTrust** | ⚠ **RISKY:** Takes away Discord's warning, so a bad link opens on the first click. Opens web links without asking if you're sure | [alwaysTrust](https://github.com/Vendicated/Vencord/tree/main/src/plugins/alwaysTrust) | native, restart |
| **AutoDndWhilePlaying** | Changes your status while a game runs and puts it back afterwards. Choose the games and apps in its settings | [autoDndWhilePlaying](https://github.com/Vendicated/Vencord/tree/main/src/plugins/autoDndWhilePlaying.discordDesktop) |  |
| **CopyFileContents** | Copies the text of files attached to messages loaded since you switched it on | [copyFileContents](https://github.com/Vendicated/Vencord/tree/main/src/plugins/copyFileContents) |  |
| **CustomIdle** | Changes when you show as idle, and can keep you idle after you come back | [customIdle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customIdle) | first set the minutes in its settings |
| **DirectFileDownload** | Saves files from messages in Downloads instead of opening your browser. Click a file's name or its download button | [directFileDownload](https://github.com/Vendicated/Vencord/tree/main/src/plugins/directFileDownload.desktop) | native |
| **InAppNotices** | Shows oncord's notices as banners inside Discord |  | native, on by default |
| **NoF1** | Keeps Discord's help page closed when you press F1 | [noF1](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noF1) | native |
| **NotificationVolume** | Sets the volume of Discord's own sounds | [notificationVolume](https://github.com/Vendicated/Vencord/tree/main/src/plugins/notificationVolume) | native, first set the volume in its settings |
| **OpenInApp** | Opens links to Spotify, Steam, Epic Games, Tidal and Apple Music in their apps | [openInApp](https://github.com/Vendicated/Vencord/tree/main/src/plugins/openInApp) | native |
| **ReplaceGoogleSearch** | Searches the web with the engine you choose. Mark text in a message, then right-click it | [replaceGoogleSearch](https://github.com/Vendicated/Vencord/tree/main/src/plugins/replaceGoogleSearch) |  |
| **ReverseImageSearch** | Searches the web for a picture in a message. Right-click a picture | [reverseImageSearch](https://github.com/Vendicated/Vencord/tree/main/src/plugins/reverseImageSearch) |  |
| **SpotifyControls** | Shows a small Spotify player above your account | [spotifyControls](https://github.com/Vendicated/Vencord/tree/main/src/plugins/spotifyControls) | native, first connect Spotify to your Discord account |
| **XSOverlay** | Shows Discord's notifications inside VR through XSOverlay | [xsOverlay](https://github.com/Vendicated/Vencord/tree/main/src/plugins/xsOverlay) |  |
<!-- /gen -->

## Developer
<!-- gen:developer -->
| Plugin | What it does | Original | Notes |
|---|---|---|---|
| **ContextMenuAPI** | Lets plugins add to the menus of people, servers, roles, groups and channels | [ContextMenuAPI](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_api/contextMenu.ts) | native, on by default |
| **Experiments** | ⚠ **RISKY:** Opens pages made for Discord's staff, and a switch there can break your Discord. Enables Discord's Staff, Experiments and Developer Options pages | [experiments](https://github.com/Vendicated/Vencord/tree/main/src/plugins/experiments) | restart |
| **MessageButtonsAPI** | Lets plugins add buttons to messages and notes under them | [MessagePopoverAPI](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_api/messagePopover.ts) | native, on by default |
| **MessageMenuAPI** | Lets plugins add entries to the menu of a message | [ContextMenuAPI](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_api/contextMenu.ts) | native, on by default |
| **ViewRaw** | Shows the raw data of messages, and copies that of people, servers and roles | [viewRaw](https://github.com/Vendicated/Vencord/tree/main/src/plugins/viewRaw) |  |
<!-- /gen -->

## What Phoenix already does

Phoenix has some of this itself, sometimes in a place that is easy to miss. This is from Phoenix 2.0.101989 (December 2026).
Discord shows some features only to some accounts, so an entry may be missing in yours.

You may not need these plugins:

- CopyUserURLs: the ⋯ menu of a profile → Copy Profile Link. The plugin adds it to a person's right-click menu.
- JumpToTop: right-click a channel → Jump To Top, or the bar of a forum post. The plugin adds a button to the top of every channel.
- NoDisplayNameStyles: Settings → Accessibility → Display Name Styles.
- ReadAllNotifications: Inbox → Unreads → Mark all as read, or Mark As Read on a server or folder. The plugin also does muted
  channels, threads and, if you want, DMs.
- RevealSpoilers: Settings → Chat → Show spoiler content → Always.
- Translate: right-click a message → Translate, where Discord has turned it on. The plugin lets you choose the language.
- VoiceDownload: right-click a voice message → Save File.

Of these, Phoenix has a part:

- AlwaysAnimate: settings for playing GIFs, animated emojis and stickers. The plugin plays them whatever those say.
- AlwaysTrust: "Trust this website" in the link warning, one site at a time.
- BlurNSFW: blurs pictures Discord finds sensitive. The plugin blurs every one in an age-restricted channel.
- CharacterCounter: a counter close to the limit. The plugin always shows it.
- ClientTheme: themes for Nitro members. The plugin takes any colour, without Nitro.
- EditUsers: friend nicknames, in DMs. The plugin renames anyone.
- GameActivityToggle: Settings → Activity Privacy.
- NoTrack: Settings → Data & Privacy asks Discord not to use the data. With the plugin it isn't sent.
- PermissionsViewer: Mod View, for moderators. The plugin works for everyone.
- PinDMs: right-click a DM → Pin DM, for one group of pins. The plugin has groups with names of your own.
- PlatformIndicators: a phone or VR mark on the status dot. The plugin shows every device.
- ReplaceGoogleSearch: Search with Google, for selected text. The plugin has other engines and takes a whole message.
- RoleColorEverywhere: Settings → Accessibility → Role Colors, for names in chat. The plugin colours them in more places.
- SilentMessages: starting a message with `@silent`.
- UserVoiceShow: "In voice" in the profile and the friends list. The plugin names the channel, for anyone.
- ViewIcons: Copy Avatar Image Link and Copy Banner Image Link in a profile. The plugin does server icons too and opens them.
- WhoReacted: right-click a message → View Reactions. The plugin puts the faces next to each reaction.

## Without the oncord page

When the native oncord page can't load (ARM64, an Intel Mac, or a Phoenix build oncord doesn't know yet),
every plugin is also a switch at the top of **Settings → Connections**, above your own connections,
which stay as they are. A risky plugin stays off at the first click there: switch it on again within a minute to say yes.

Or switch plugins in `.config/oncord/settings.json` in your home folder, then restart Discord:

```json
{"plugins": {"ClearURLs": true, "NoTrack": true}}
```
