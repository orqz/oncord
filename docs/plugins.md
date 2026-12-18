# Plugins

Switch a plugin in **Settings → oncord → Plugins**. Its own settings are behind the cog next to its switch. Some plugins also add
entries to Discord's right-click menus, under **oncord ▸**. Plugins start off, except the few marked "on by default".

A plugin that is only about looks never changes your name, avatar or profile for other people.

Most are ports of [Vencord](https://github.com/Vendicated/Vencord) plugins, rewritten for Phoenix. The third column links to the
original. What differs is in [vencord-plugins.md](vencord-plugins.md).

In the notes, "native" means that it needs oncord's native part, which works on x86-64 Windows and Linux and on Apple silicon Macs.
"Restart" means that it takes effect when Discord starts again.

## Chat
<!-- gen:chat -->
| Plugin | What it does | Vencord's | Notes |
|---|---|---|---|
| **BetterGifAltText** | Describes GIFs by their name or tags instead of the word GIF. Screen readers read it out, nothing changes on screen | [betterGifAltText](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterGifAltText) |  |
| **BetterGifPicker** | Opens the GIF picker on your favourites | [betterGifPicker](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterGifPicker) | native |
| **BetterSearch** | Adds hidden search filters, such as repliedToUserId and mentionEveryone. Type them into Discord's search | [betterSearch](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterSearch) |  |
| **BetterUploadButton** | Opens the file picker when you click the plus button in the chat bar | [betterUploadButton](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterUploadButton) | native |
| **CharacterCounter** | Counts the characters of your message in the chat bar | [characterCounter](https://github.com/Vendicated/Vencord/tree/main/src/plugins/characterCounter) | native |
| **CopyEmojiMarkdown** | Copies the text codes of a message's custom emojis. Right-click the message, then oncord | [copyEmojiMarkdown](https://github.com/Vendicated/Vencord/tree/main/src/plugins/copyEmojiMarkdown) |  |
| **CustomCommands** | Sends a saved message when you type a dot and its name | [customCommands](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customCommands) | first write your messages in its settings |
| **Dearrow** | Replaces YouTube titles and thumbnails, and sends the video IDs to DeArrow | [dearrow](https://github.com/Vendicated/Vencord/tree/main/src/plugins/dearrow) |  |
| **FakeNitro** | Sends emojis and stickers you'd need Nitro for as links to their pictures | [fakeNitro](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fakeNitro) | native |
| **FavoriteEmojiFirst** | Puts your favourite emojis first in the suggestions | [favEmojiFirst](https://github.com/Vendicated/Vencord/tree/main/src/plugins/favEmojiFirst) | native |
| **FullSearchContext** | Adds the plugins' message menu entries to search results' menus too | [fullSearchContext](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fullSearchContext) | native, first switch on a plugin that adds to message menus |
| **GifPaste** | Puts the GIF you pick in the chat bar instead of sending it | [gifPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/gifPaste) | native |
| **GifProviderSwitcher** | Fills the GIF picker from Giphy with your own API key | [gifProviderSwitcher](https://github.com/Vendicated/Vencord/tree/main/src/plugins/gifProviderSwitcher) | first add your API key in its settings |
| **GreetStickerPicker** | Sends the welcome sticker you chose instead of a random one | [greetStickerPicker](https://github.com/Vendicated/Vencord/tree/main/src/plugins/greetStickerPicker) | first pick a sticker in its settings |
| **HideMedia** | Hides the pictures, files and embeds of any message you choose. Right-click the message, then oncord | [hideAttachments](https://github.com/Vendicated/Vencord/tree/main/src/plugins/hideAttachments) | native |
| **ILoveSpam** | Shows messages that Discord hides as likely spam | [iLoveSpam](https://github.com/Vendicated/Vencord/tree/main/src/plugins/iLoveSpam) |  |
| **ImageFilename** | Tells you the file names of a message's pictures. Right-click the message, then oncord | [imageFilename](https://github.com/Vendicated/Vencord/tree/main/src/plugins/imageFilename) |  |
| **ImageLink** | Keeps the link of a picture visible when it's the whole message | [imageLink](https://github.com/Vendicated/Vencord/tree/main/src/plugins/imageLink) | native, restart |
| **JumpToTop** | Copies a link to the first message of a channel. Right-click any message there, then oncord | [jumpToTop](https://github.com/Vendicated/Vencord/tree/main/src/plugins/jumpToTop) |  |
| **KeywordNotify** | Tells you when someone writes one of your keywords |  | first add your keywords in its settings |
| **MentionAvatars** | Shows the person's avatar next to every mention of them | [mentionAvatars](https://github.com/Vendicated/Vencord/tree/main/src/plugins/mentionAvatars) | native |
| **MessageClickActions** | Starts an edit or a reply when you double click a message | [messageClickActions](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageClickActions) | native |
| **MessageLatency** | Shows which messages took long to arrive | [messageLatency](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLatency) | native |
| **MessageLinkEmbeds** | Shows the message behind a message link | [messageLinkEmbeds](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLinkEmbeds) |  |
| **MessageLogger** | Keeps deleted messages and the earlier text of edited ones | [messageLogger](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLogger) | native |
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
| **petpet** | Makes a GIF of a hand petting someone's avatar. Right-click a person, then oncord | [petpet](https://github.com/Vendicated/Vencord/tree/main/src/plugins/petpet) |  |
| **PinDMs** | Sorts DMs into groups with a title, at the top of the DM list. Right-click a DM or group chat, then oncord | [pinDms](https://github.com/Vendicated/Vencord/tree/main/src/plugins/pinDms) | native |
| **QuickMention** | Starts a mention of a message's author. Right-click a message, then oncord | [quickMention](https://github.com/Vendicated/Vencord/tree/main/src/plugins/quickMention) | native |
| **QuickReply** | Starts replies and edits from the keyboard. Press Ctrl and Up to reply, and Shift with them to edit | [quickReply](https://github.com/Vendicated/Vencord/tree/main/src/plugins/quickReply) | native |
| **ReplyTimestamp** | Shows when the message being replied to was sent | [replyTimestamp](https://github.com/Vendicated/Vencord/tree/main/src/plugins/replyTimestamp) | native |
| **RevealSpoilers** | Shows other people's messages with their spoilers already open | [revealAllSpoilers](https://github.com/Vendicated/Vencord/tree/main/src/plugins/revealAllSpoilers) |  |
| **SendTimestamps** | Turns times you write into timestamps for everyone's time zone. Write 18:30 between two backticks | [sendTimestamps](https://github.com/Vendicated/Vencord/tree/main/src/plugins/sendTimestamps) |  |
| **SilentMessages** | Sends your next message without a notification | [silentMessageToggle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/silentMessageToggle) | native, first click the bell in the chat bar |
| **SpotifyShareCommands** | Sends what you're listening to when you type .track, .album or .artist | [spotifyShareCommands](https://github.com/Vendicated/Vencord/tree/main/src/plugins/spotifyShareCommands) | first connect Spotify to your Discord account |
| **StickerPaste** | Puts the sticker you pick in the chat bar instead of sending it | [stickerPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/stickerPaste) |  |
| **TextReplace** | Replaces words in the messages you send by your own rules | [textReplace](https://github.com/Vendicated/Vencord/tree/main/src/plugins/textReplace) | first write your rules in its settings |
| **Translate** | Translates a message into your language with Google Translate. Right-click a message, then oncord | [translate](https://github.com/Vendicated/Vencord/tree/main/src/plugins/translate) |  |
| **TypingIndicator** | Shows dots on the channels where someone is typing | [typingIndicator](https://github.com/Vendicated/Vencord/tree/main/src/plugins/typingIndicator) | native |
| **TypingTweaks** | Names the people who are typing instead of saying several are | [typingTweaks](https://github.com/Vendicated/Vencord/tree/main/src/plugins/typingTweaks) | native |
| **Unindent** | Removes needless indentation from code blocks | [unindent](https://github.com/Vendicated/Vencord/tree/main/src/plugins/unindent) |  |
| **UnsuppressEmbeds** | Hides the link previews of a message, or brings them back. Right-click the message, then oncord | [unsuppressEmbeds](https://github.com/Vendicated/Vencord/tree/main/src/plugins/unsuppressEmbeds) |  |
| **UserMessagesPronouns** | Shows people's pronouns next to their name | [userMessagesPronouns](https://github.com/Vendicated/Vencord/tree/main/src/plugins/userMessagesPronouns) | native |
| **ValidReply** | Fills in replies that Discord shows without their message | [validReply](https://github.com/Vendicated/Vencord/tree/main/src/plugins/validReply) |  |
| **ValidUser** | Shows real names in unknown mentions, sometimes only after you click them | [validUser](https://github.com/Vendicated/Vencord/tree/main/src/plugins/validUser) |  |
| **WhoReacted** | Shows who reacted, and sends Discord requests for that while you scroll | [whoReacted](https://github.com/Vendicated/Vencord/tree/main/src/plugins/whoReacted) | native |
<!-- /gen -->

## Appearance
<!-- gen:appearance -->
| Plugin | What it does | Vencord's | Notes |
|---|---|---|---|
| **AlwaysAnimate** | Plays animated emojis, GIFs and stickers whatever Discord's own settings say | [alwaysAnimate](https://github.com/Vendicated/Vencord/tree/main/src/plugins/alwaysAnimate) | native, restart |
| **ClientTheme** | Tints Discord's backgrounds with a colour you pick. With a Nitro gradient theme on, only panels, fields and borders are tinted | [clientTheme](https://github.com/Vendicated/Vencord/tree/main/src/plugins/clientTheme) | native, first pick a colour in its settings |
| **ColorSighted** | Turns status dots back into plain coloured circles | [colorSighted](https://github.com/Vendicated/Vencord/tree/main/src/plugins/colorSighted) | native, restart |
| **DontRoundMyTimestamps** | Counts only whole units in relative times, so 7.6 years is 7 and not 8 | [dontRoundMyTimestamps](https://github.com/Vendicated/Vencord/tree/main/src/plugins/dontRoundMyTimestamps) | native, restart |
| **HideActivities** | Hides what other people are playing or listening to |  |  |
| **IrcColors** | Gives everyone in chat a name colour of their own | [ircColors](https://github.com/Vendicated/Vencord/tree/main/src/plugins/ircColors) | native |
| **LoadingQuotes** | Shows oncord's own lines, or yours, while Discord connects. You only see them when connecting takes a while | [loadingQuotes](https://github.com/Vendicated/Vencord/tree/main/src/plugins/loadingQuotes) | native |
| **NoAvatarDecorations** | Hides the frames around other people's avatars |  |  |
| **NoDisplayNameStyles** | Shows other people's names in plain text |  |  |
| **NoNameplates** | Hides the pictures behind other people's names in the lists |  |  |
| **NoPendingCount** | Removes the badge for waiting friend requests | [noPendingCount](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noPendingCount) | native, restart |
| **NoServerTags** | Hides the server tags next to other people's names |  |  |
| **NoTypingAnimation** | Stops the typing dots from moving, which saves some CPU | [noTypingAnimation](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noTypingAnimation) | native, restart |
| **Oneko** | Adds a small cat that follows your mouse around the window | [oneko](https://github.com/Vendicated/Vencord/tree/main/src/plugins/oneko) | native |
| **PlainFolderIcon** | Shows closed server folders as a plain folder | [plainFolderIcon](https://github.com/Vendicated/Vencord/tree/main/src/plugins/plainFolderIcon) | native, restart |
| **QuickCSS** | Recolours Discord with colours you pick or a CSS file |  | native, first pick colours on the Themes page |
| **RoleColorEverywhere** | Shows mentions in the person's role colour | [roleColorEverywhere](https://github.com/Vendicated/Vencord/tree/main/src/plugins/roleColorEverywhere) | native |
| **ShowMeYourName** | Shows other people's usernames next to nicknames or in place of them | [showMeYourName](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showMeYourName) |  |
<!-- /gen -->

## Privacy
<!-- gen:privacy -->
| Plugin | What it does | Vencord's | Notes |
|---|---|---|---|
| **AnonymiseFileNames** | Gives the files you upload random names | [anonymiseFileNames](https://github.com/Vendicated/Vencord/tree/main/src/plugins/anonymiseFileNames) | native |
| **BetterSessions** | Tells you when a new device logs in to your account | [betterSessions](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterSessions) |  |
| **BlurNSFW** | Blurs uploaded pictures in age-restricted channels, but not link previews | [blurNsfw](https://github.com/Vendicated/Vencord/tree/main/src/plugins/blurNsfw) |  |
| **ClearURLs** | Removes tracking from the links you send | [clearURLs](https://github.com/Vendicated/Vencord/tree/main/src/plugins/clearURLs) |  |
| **GameActivityToggle** | Switches your game activity on and off in one step | [gameActivityToggle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/gameActivityToggle) | first switch off Game activity in its settings |
| **IgnoreActivities** | Keeps the games and activities you choose off your profile | [ignoreActivities](https://github.com/Vendicated/Vencord/tree/main/src/plugins/ignoreActivities) | first choose what to hide in its settings |
| **NoTrack** | Keeps usage data from reaching Discord | [noTrack](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_core/noTrack.ts) | on by default |
| **SilentTyping** | Hides from others that you're typing | [silentTyping](https://github.com/Vendicated/Vencord/tree/main/src/plugins/silentTyping) | native |
<!-- /gen -->

## Voice
<!-- gen:voice -->
| Plugin | What it does | Vencord's | Notes |
|---|---|---|---|
| **BiggerStreamPreview** | Opens a stream's preview picture at full size. Right-click someone who is streaming, then oncord | [biggerStreamPreview](https://github.com/Vendicated/Vencord/tree/main/src/plugins/biggerStreamPreview) |  |
| **CallTimer** | Shows how long you've been in the current call | [callTimer](https://github.com/Vendicated/Vencord/tree/main/src/plugins/callTimer) | native |
| **DisableCallIdle** | Keeps you in quiet calls that Discord would end or move you out of | [disableCallIdle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/disableCallIdle) | native |
| **SecretRingToneEnabler** | Rings with Discord's rare secret ringtone on every call | [secretRingTone](https://github.com/Vendicated/Vencord/tree/main/src/plugins/secretRingTone) | native, restart |
| **UserVoiceShow** | Tells you which voice channel someone is in. Right-click a person, then oncord | [userVoiceShow](https://github.com/Vendicated/Vencord/tree/main/src/plugins/userVoiceShow) |  |
| **VcNarrator** | Reads out who joins, leaves or moves in your voice channel. On Linux it needs spd-say or the free program espeak-ng | [vcNarrator](https://github.com/Vendicated/Vencord/tree/main/src/plugins/vcNarrator) |  |
| **VoiceChatDoubleClick** | Waits for a double click before joining a voice channel | [vcDoubleClick](https://github.com/Vendicated/Vencord/tree/main/src/plugins/vcDoubleClick) | native |
| **VoiceDownload** | Downloads voice messages as audio files. Right-click the message, then oncord | [voiceDownload](https://github.com/Vendicated/Vencord/tree/main/src/plugins/voiceDownload) |  |
| **VolumeBooster** | Raises the volume of people and streams past 200% | [volumeBooster](https://github.com/Vendicated/Vencord/tree/main/src/plugins/volumeBooster) | native, restart |
<!-- /gen -->

## Servers & Members
<!-- gen:servers_members -->
| Plugin | What it does | Vencord's | Notes |
|---|---|---|---|
| **BetterFolders** | Closes other server folders when you open one | [betterFolders](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterFolders) | native |
| **BetterRoleContext** | Adds copying a role's colour and opening its icon to the role menu. Right-click a role in a profile, then oncord | [betterRoleContext](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterRoleContext) | native |
| **BetterRoleDot** | Adds copying a role's colour as hex, RGB or HSL to the role menu. Right-click a role in a profile, then oncord | [betterRoleDot](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterRoleDot) | native |
| **ExpressionManager** | Copies the custom emojis of a message into its server, after asking you. Right-click the message, then oncord | [expressionManager](https://github.com/Vendicated/Vencord/tree/main/src/plugins/expressionManager) |  |
| **ForceOwnerCrown** | Shows the crown of the server owner even in big servers | [forceOwnerCrown](https://github.com/Vendicated/Vencord/tree/main/src/plugins/forceOwnerCrown) | native |
| **FriendInvites** | Makes and cancels links that add you as a friend. Right-click yourself in a member list, then oncord | [friendInvites](https://github.com/Vendicated/Vencord/tree/main/src/plugins/friendInvites) |  |
| **MemberCount** | Counts a server's members, in total and online, above the member list | [memberCount](https://github.com/Vendicated/Vencord/tree/main/src/plugins/memberCount) | native |
| **MutedServersActivityBadge** | Shows the voice and event badges of muted servers too | [mutedServersActivityBadge](https://github.com/Vendicated/Vencord/tree/main/src/plugins/mutedServersActivityBadge) | native, restart |
| **NewGuildSettings** | Mutes every server you join, which is saved on your account | [newGuildSettings](https://github.com/Vendicated/Vencord/tree/main/src/plugins/newGuildSettings) |  |
| **OverrideForumDefaults** | Opens forum channels with the layout and order you prefer | [overrideForumDefaults](https://github.com/Vendicated/Vencord/tree/main/src/plugins/overrideForumDefaults) |  |
| **PauseInvitesForever** | Pauses a server's invites until you turn them back on, after asking you. Right-click a server, then oncord | [pauseInvitesForever](https://github.com/Vendicated/Vencord/tree/main/src/plugins/pauseInvitesForever) |  |
| **PermissionsViewer** | Copies a list of someone's permissions and the roles that give them. Right-click a person in a server, then oncord | [permissionsViewer](https://github.com/Vendicated/Vencord/tree/main/src/plugins/permissionsViewer) |  |
| **ReadAllNotifications** | Marks what is unread in all your servers as read, after asking you. Right-click any server, then oncord | [readAllNotificationsButton](https://github.com/Vendicated/Vencord/tree/main/src/plugins/readAllNotificationsButton) |  |
| **RelationshipNotifier** | Tells you when you lose a friend, group or server | [relationshipNotifier](https://github.com/Vendicated/Vencord/tree/main/src/plugins/relationshipNotifier) |  |
| **ServerInfo** | Shows the owner, age, members and boosts of a server. Right-click the server, then oncord | [serverInfo](https://github.com/Vendicated/Vencord/tree/main/src/plugins/serverInfo) |  |
| **ServerListIndicators** | Shows how many friends are online and how many servers you're in | [serverListIndicators](https://github.com/Vendicated/Vencord/tree/main/src/plugins/serverListIndicators) | native |
| **ShowHiddenChannels** | Lists the channels you can't open, and who can if Discord says so | [showHiddenChannels](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showHiddenChannels) | native, Linux, Windows only, restart |
| **ShowHiddenThings** | Shows details that Discord keeps for moderators. Right-click a person or a server, then oncord | [showHiddenThings](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showHiddenThings) |  |
| **ShowTimeoutDuration** | Shows when someone's timeout ends, next to their name | [showTimeoutDuration](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showTimeoutDuration) | native |
<!-- /gen -->

## Profiles
<!-- gen:profiles -->
| Plugin | What it does | Vencord's | Notes |
|---|---|---|---|
| **AlwaysExpandRoles** | Opens profiles with the full list of roles | [alwaysExpandRoles](https://github.com/Vendicated/Vencord/tree/main/src/plugins/alwaysExpandRoles) | native, restart |
| **CopyUserURLs** | Copies the link to someone's profile. Right-click a person, then oncord | [copyUserURLs](https://github.com/Vendicated/Vencord/tree/main/src/plugins/copyUserURLs) |  |
| **CustomRPC** | Shows an activity of your own making on your profile | [customRPC](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customRPC) | first give the activity a name in its settings |
| **Decor** | Shows the avatar decorations people chose at Decor | [decor](https://github.com/Vendicated/Vencord/tree/main/src/plugins/decor) |  |
| **EditUsers** | Gives other people names that only you see | [editUsers](https://github.com/Vendicated/Vencord/tree/main/src/plugins/editUsers) | first write names in its settings |
| **FakeProfileThemes** | Shows the theme colours other people hide in their bio, without Nitro | [fakeProfileThemes](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fakeProfileThemes) |  |
| **MusicRichPresence** | Shows the music you scrobble as your activity | [musicRichPresence](https://github.com/Vendicated/Vencord/tree/main/src/plugins/musicRichPresence) | first fill in your application ID, username and API key in its settings |
| **MutualGroupDMs** | Lists the group chats you share with someone. Right-click a person, then oncord | [mutualGroupDMs](https://github.com/Vendicated/Vencord/tree/main/src/plugins/mutualGroupDMs) |  |
| **NoProfileThemes** | Hides the colours and effects of other people's profiles | [noProfileThemes](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noProfileThemes) |  |
| **OncordBadges** | Shows the badges of oncord's developers and contributors | [BadgeAPI](https://github.com/Vendicated/Vencord/tree/main/src/plugins/_api/badges) | on by default |
| **PlatformIndicators** | Shows which devices people are online on | [platformIndicators](https://github.com/Vendicated/Vencord/tree/main/src/plugins/platformIndicators) | native |
| **ShowConnections** | Shows the accounts someone linked to their profile. Right-click a person, then oncord | [showConnections](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showConnections) |  |
| **UnlockedAvatarZoom** | Lets you zoom in further when you crop an avatar | [unlockedAvatarZoom](https://github.com/Vendicated/Vencord/tree/main/src/plugins/unlockedAvatarZoom) | native, restart |
| **USRBG** | Shows free profile banners from the USRBG project | [usrbg](https://github.com/Vendicated/Vencord/tree/main/src/plugins/usrbg) | restart |
| **ViewIcons** | Opens avatars, banners and icons at full size. Right-click a person, server or message, then oncord | [viewIcons](https://github.com/Vendicated/Vencord/tree/main/src/plugins/viewIcons) |  |
<!-- /gen -->

## Utility
<!-- gen:utility -->
| Plugin | What it does | Vencord's | Notes |
|---|---|---|---|
| **AlwaysTrust** | Opens web links without asking if you're sure | [alwaysTrust](https://github.com/Vendicated/Vencord/tree/main/src/plugins/alwaysTrust) | native, restart |
| **AutoDndWhilePlaying** | Changes your status while a game runs and puts it back afterwards | [autoDndWhilePlaying](https://github.com/Vendicated/Vencord/tree/main/src/plugins/autoDndWhilePlaying.discordDesktop) |  |
| **CopyFileContents** | Copies the text of files attached to messages loaded since you switched it on. Right-click the message, then oncord | [copyFileContents](https://github.com/Vendicated/Vencord/tree/main/src/plugins/copyFileContents) |  |
| **CustomIdle** | Changes when you show as idle, and can keep you idle after you come back | [customIdle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customIdle) | first set the minutes in its settings |
| **InAppNotices** | Shows oncord's notices as banners inside Discord |  | native, on by default |
| **NotificationVolume** | Sets the volume of Discord's own sounds | [notificationVolume](https://github.com/Vendicated/Vencord/tree/main/src/plugins/notificationVolume) | native, first set the volume in its settings |
| **OpenInApp** | Opens links to Spotify, Steam, Epic Games, Tidal and Apple Music in their apps | [openInApp](https://github.com/Vendicated/Vencord/tree/main/src/plugins/openInApp) | native |
| **ReplaceGoogleSearch** | Searches the web with the engine you choose. Right-click a message, then oncord | [replaceGoogleSearch](https://github.com/Vendicated/Vencord/tree/main/src/plugins/replaceGoogleSearch) |  |
| **ReverseImageSearch** | Searches the web for a picture in a message. Right-click the message, then oncord | [reverseImageSearch](https://github.com/Vendicated/Vencord/tree/main/src/plugins/reverseImageSearch) |  |
| **SpotifyControls** | Shows a small Spotify player above your account | [spotifyControls](https://github.com/Vendicated/Vencord/tree/main/src/plugins/spotifyControls) | native, first connect Spotify to your Discord account |
| **XSOverlay** | Shows Discord's notifications inside VR through XSOverlay | [xsOverlay](https://github.com/Vendicated/Vencord/tree/main/src/plugins/xsOverlay) |  |
<!-- /gen -->

## Developer
<!-- gen:developer -->
| Plugin | What it does | Vencord's | Notes |
|---|---|---|---|
| **ContextMenuAPI** | Lets plugins add entries to the menus of people, servers, roles and group chats | [ContextMenuAPI](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_api/contextMenu.ts) | native, on by default |
| **MessageMenuAPI** | Lets plugins add entries to the menu of a message | [ContextMenuAPI](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_api/contextMenu.ts) | native, on by default |
| **ViewRaw** | Copies the raw data of messages, people, servers and roles. Right-click one of them, then oncord | [viewRaw](https://github.com/Vendicated/Vencord/tree/main/src/plugins/viewRaw) |  |
<!-- /gen -->

## What Phoenix already does

Phoenix has some of this itself, sometimes in a place that is easy to miss. This is from Phoenix 2.0.101989 (December 2026).
Discord shows some features only to some accounts, so an entry may be missing in yours.

You may not need these plugins:

- CopyUserURLs: the ⋯ menu of a profile → Copy Profile Link. The plugin adds it to a person's right-click menu.
- JumpToTop: right-click a channel → Jump To Top, or the bar of a forum post. The plugin adds it to a message's menu.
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
- RoleColorEverywhere: Settings → Accessibility → Role Colors, for names. The plugin colours mentions.
- SilentMessages: starting a message with `@silent`.
- UserVoiceShow: "In voice" in the profile and the friends list. The plugin names the channel, for anyone.
- ViewIcons: Copy Avatar Image Link and Copy Banner Image Link in a profile. The plugin does server icons too and opens them.
- WhoReacted: right-click a message → View Reactions. The plugin puts the faces next to each reaction.

## Without the oncord page

When the native oncord page can't load (ARM64, an Intel Mac, or a Phoenix build oncord doesn't know yet),
every plugin is also a switch at the top of **Settings → Connections**, above your own connections,
which stay as they are.

Or switch plugins in `.config/oncord/settings.json` in your home folder, then restart Discord:

```json
{"plugins": {"ClearURLs": true, "NoTrack": true}}
```
