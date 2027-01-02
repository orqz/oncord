# Vencord's plugins in oncord

Most oncord plugins are ports of [Vencord](https://github.com/Vendicated/Vencord) plugins. This lists Vencord's plugins (December
2026), what each is called here and how it differs. A name links to the original's source.

- data: a Python plugin that changes the data between Phoenix and Discord. It works on every system and usually survives a
  Phoenix update.
- native: changes what Phoenix draws, so it needs oncord's native part.
- built in: Phoenix already does it. Not needed: Phoenix doesn't have the problem.

Phoenix has no place for most of a plugin's own buttons and chat bar icons, so those are settings here, or entries in
right-click menus: under oncord ▸, or in the menu itself for some that Vencord has there. The entries need the native part
too, also for a data plugin. Settings have Vencord's names, and its defaults unless this page says otherwise.

| Vencord | oncord | How | Here |
|---|---|---|---|
| [accountPanelServerProfile](https://github.com/Vendicated/Vencord/tree/main/src/plugins/accountPanelServerProfile) | AccountPanelServerProfile | native | A right click opens the server profile at once, without a menu in between. The setting swaps the two clicks. |
| [addAttachments](https://github.com/Vendicated/Vencord/tree/main/src/plugins/addAttachments) | AddAttachments | native | Its button is on your message, without starting an edit first. It asks before it uploads. Files can't be pasted into an edit. |
| [alwaysAnimate](https://github.com/Vendicated/Vencord/tree/main/src/plugins/alwaysAnimate) | AlwaysAnimate | native | Emojis, GIFs and stickers; avatars, server icons and server banners each with a setting, off at first. Only what is on screen moves. Not done: banners in profiles and moving names. |
| [alwaysExpandRoles](https://github.com/Vendicated/Vencord/tree/main/src/plugins/alwaysExpandRoles) | AlwaysExpandRoles | native | The same. |
| [alwaysTrust](https://github.com/Vendicated/Vencord/tree/main/src/plugins/alwaysTrust) | AlwaysTrust | native | Web links and downloads. Links to other apps still ask, and Discord's blocked sites stay blocked. |
| [anonymiseFileNames](https://github.com/Vendicated/Vencord/tree/main/src/plugins/anonymiseFileNames) | AnonymiseFileNames | native | The same. |
| [autoDndWhilePlaying](https://github.com/Vendicated/Vencord/tree/main/src/plugins/autoDndWhilePlaying.discordDesktop) | AutoDndWhilePlaying | data | Changes the status others see, not the one saved in your account. You can choose the games and apps it's for. |
| [BadgeAPI](https://github.com/Vendicated/Vencord/tree/main/src/plugins/_api/badges) | OncordBadges | data | oncord's own list of badges. |
| [betterFolders](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterFolders) | BetterFolders | native | The folder sidebar without dragging, its animation as a setting, and opening and closing folders by where you go. An open folder always keeps its small icons in the list. |
| [betterGifAltText](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterGifAltText) | BetterGifAltText | data | GIFs sent as files; those from the picker have no text to change. |
| [betterGifPicker](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterGifPicker) | BetterGifPicker | native | The same. |
| [betterRoleContext](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterRoleContext) | BetterRoleContext | native | Copy Role Colour and Open Role Icon. Editing a role is Phoenix's own entry. |
| [betterRoleDot](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterRoleDot) | BetterRoleDot | native | Click the dot, or use the role's menu. A click copies the first colour of a gradient, the menu all. Dot and coloured name together, a setting, in chat and the member list. |
| [betterSearch](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterSearch) | BetterSearch | data | No suggestions while you type a filter; its settings list them all. |
| [betterSessions](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterSessions) | BetterSessions | data | You name your devices in its settings, and Discord's Devices page shows the names; no exact times and no icons for the app there. |
| [betterUploadButton](https://github.com/Vendicated/Vencord/tree/main/src/plugins/betterUploadButton) | BetterUploadButton | native | Shift+click opens the menu, instead of a right click. |
| [biggerStreamPreview](https://github.com/Vendicated/Vencord/tree/main/src/plugins/biggerStreamPreview) | BiggerStreamPreview | data | From the person's menu, in Discord's viewer. Not in the menu of the stream itself. |
| [blurNsfw](https://github.com/Vendicated/Vencord/tree/main/src/plugins/blurNsfw) | BlurNSFW | data | Pictures become spoilers, opened with a click. Embeds aren't covered. |
| [callTimer](https://github.com/Vendicated/Vencord/tree/main/src/plugins/callTimer) | CallTimer | native | Above your account. |
| [characterCounter](https://github.com/Vendicated/Vencord/tree/main/src/plugins/characterCounter) | CharacterCounter | native | Phoenix's own counter, always shown. |
| [clearURLs](https://github.com/Vendicated/Vencord/tree/main/src/plugins/clearURLs) | ClearURLs | data | The same. |
| [clientTheme](https://github.com/Vendicated/Vencord/tree/main/src/plugins/clientTheme) | ClientTheme | native | Backgrounds; text and accent colours stay Phoenix's. |
| [colorSighted](https://github.com/Vendicated/Vencord/tree/main/src/plugins/colorSighted) | ColorSighted | native | The phone shape stays. |
| [ContextMenuAPI](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_api/contextMenu.ts) | ContextMenuAPI | native | The menus of people, servers, roles, group chats and channels. |
| [ContextMenuAPI](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_api/contextMenu.ts) | MessageMenuAPI | native | The menu of a message. |
| [copyEmojiMarkdown](https://github.com/Vendicated/Vencord/tree/main/src/plugins/copyEmojiMarkdown) | CopyEmojiMarkdown | data | In an emoji's menu in chat. A reaction has none: there from the message's menu, for all of them. |
| [copyFileContents](https://github.com/Vendicated/Vencord/tree/main/src/plugins/copyFileContents) | CopyFileContents | data | The button is over the message, not on the file. |
| [copyUserURLs](https://github.com/Vendicated/Vencord/tree/main/src/plugins/copyUserURLs) | CopyUserURLs | data | The same. |
| [customCommands](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customCommands) | CustomCommands | data | Added, changed and deleted in the settings, not with /tags. |
| [customIdle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customIdle) | CustomIdle | data | Can't make you idle sooner than Phoenix does. |
| [customRPC](https://github.com/Vendicated/Vencord/tree/main/src/plugins/customRPC) | CustomRPC | data | No preview of the activity. |
| [dearrow](https://github.com/Vendicated/Vencord/tree/main/src/plugins/dearrow) | Dearrow | data | The button is over the message, not on the video. |
| [decor](https://github.com/Vendicated/Vencord/tree/main/src/plugins/decor) | Decor | data | Shows decorations; you choose yours on Decor's site. |
| [disableCallIdle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/disableCallIdle) | DisableCallIdle | native | The same. |
| [directFileDownload](https://github.com/Vendicated/Vencord/tree/main/src/plugins/directFileDownload.desktop) | DirectFileDownload | native | Files go to Downloads, with a message when they're saved. Pictures and videos still open in the browser. |
| [dontRoundMyTimestamps](https://github.com/Vendicated/Vencord/tree/main/src/plugins/dontRoundMyTimestamps) | DontRoundMyTimestamps | native | The same. |
| [editUsers](https://github.com/Vendicated/Vencord/tree/main/src/plugins/editUsers) | EditUsers | native | The window has the name, picture and name colour (in chat only); no banner, pronouns or tags in it. |
| [experiments](https://github.com/Vendicated/Vencord/tree/main/src/plugins/experiments) | Experiments | data | Enables Phoenix's Staff, Experiments and Developer Options pages via the local user flags. |
| [expressionManager](https://github.com/Vendicated/Vencord/tree/main/src/plugins/expressionManager) | ExpressionManager | data | Five emojis at a time. In the menu of an emoji or a message with a sticker, after a question. Not for reactions, and not for Discord's own moving stickers. |
| [fakeNitro](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fakeNitro) | FakeNitro | native | Emojis and stickers only, sent as links to their pictures, and such links shown as what they are. The rest of it is left out. |
| [fakeProfileThemes](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fakeProfileThemes) | FakeProfileThemes | data | The two colours and the copy button are in its settings, not beside Discord's profile editor, and there is no preview. |
| [favEmojiFirst](https://github.com/Vendicated/Vencord/tree/main/src/plugins/favEmojiFirst) | FavoriteEmojiFirst | native | The same. |
| [forceOwnerCrown](https://github.com/Vendicated/Vencord/tree/main/src/plugins/forceOwnerCrown) | ForceOwnerCrown | native | The same. |
| [friendInvites](https://github.com/Vendicated/Vencord/tree/main/src/plugins/friendInvites) | FriendInvites | native | The same. Also in your own right-click menu. |
| [fullSearchContext](https://github.com/Vendicated/Vencord/tree/main/src/plugins/fullSearchContext) | FullSearchContext | native | Adds the plugins' entries. Replying and reacting need the open chat, so they stay out. |
| [gameActivityToggle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/gameActivityToggle) | GameActivityToggle | native | The button beside the microphone; no old icon and no Spotify switch. |
| [gifPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/gifPaste) | GifPaste | native | The same. |
| [gifProviderSwitcher](https://github.com/Vendicated/Vencord/tree/main/src/plugins/gifProviderSwitcher) | GifProviderSwitcher | data | Giphy only, with your own key; set in the settings, not in the picker. |
| [greetStickerPicker](https://github.com/Vendicated/Vencord/tree/main/src/plugins/greetStickerPicker) | GreetStickerPicker | data | In the menu of a welcome message, or one chosen beforehand for the wave button. |
| [hideAttachments](https://github.com/Vendicated/Vencord/tree/main/src/plugins/hideAttachments) | HideMedia | native | The same. |
| [ignoreActivities](https://github.com/Vendicated/Vencord/tree/main/src/plugins/ignoreActivities) | IgnoreActivities | data | The switches are in its settings, one for each game and app seen lately, not in Registered Games. |
| [iLoveSpam](https://github.com/Vendicated/Vencord/tree/main/src/plugins/iLoveSpam) | ILoveSpam | data | The same. |
| [imageFilename](https://github.com/Vendicated/Vencord/tree/main/src/plugins/imageFilename) | ImageFilename | data | The tooltip is on a button over the message, not on the picture. |
| [imageLink](https://github.com/Vendicated/Vencord/tree/main/src/plugins/imageLink) | ImageLink | native | The same. |
| [imageZoom](https://github.com/Vendicated/Vencord/tree/main/src/plugins/imageZoom) | ImageZoom | native | No setting for sharp pixels. A short click zooms in as always, and once a picture is bigger than the window you move it instead. |
| implicitRelationships | — | not in oncord | Discord answers "not found" to the address of these scores, also the one Phoenix has. |
| [ircColors](https://github.com/Vendicated/Vencord/tree/main/src/plugins/ircColors) | IrcColors | native | The same. |
| [jumpToTop](https://github.com/Vendicated/Vencord/tree/main/src/plugins/jumpToTop) | JumpToTop | native | Same button, before the pins. A message's menu also copies the link. |
| keepCurrentChannel | — | built in | Phoenix remembers the channel per account. |
| [loadingQuotes](https://github.com/Vendicated/Vencord/tree/main/src/plugins/loadingQuotes) | LoadingQuotes | native | oncord's own lines and yours. No event lines. Phoenix shows its connecting screen only when it has to wait: after signing in, or on a slow connection. |
| [memberCount](https://github.com/Vendicated/Vencord/tree/main/src/plugins/memberCount) | MemberCount | native | Above the member list, threads included. Also in a server icon's tooltip. No tooltips on the counts. Also in the server's menu. |
| [mentionAvatars](https://github.com/Vendicated/Vencord/tree/main/src/plugins/mentionAvatars) | MentionAvatars | native | The pictures don't move when you point at them, and stand beside the coloured box. A role's own icon shows once oncord has seen the role change or its server load in full; until then the plain one. |
| [messageClickActions](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageClickActions) | MessageClickActions | native | Edit and reply. Deleting by click is left out on purpose. |
| [messageLatency](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLatency) | MessageLatency | native | The same. |
| [messageLinkEmbeds](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLinkEmbeds) | MessageLinkEmbeds | data | The same, with a small preview as a setting. No own background. |
| [messageLogger](https://github.com/Vendicated/Vencord/tree/main/src/plugins/messageLogger) | MessageLogger | native | Icons and embeds of a deleted message keep their colours. |
| [MessagePopoverAPI](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_api/messagePopover.ts) | MessageButtonsAPI | native | The same place. Also draws plugins' texts under messages. |
| [moreQuickReactions](https://github.com/Vendicated/Vencord/tree/main/src/plugins/moreQuickReactions) | MoreQuickReactions | native | The same. |
| [musicRichPresence](https://github.com/Vendicated/Vencord/tree/main/src/plugins/musicRichPresence) | MusicRichPresence | data | The music apps on your computer, or Last.fm and ListenBrainz with your own keys where they are needed. |
| [mutedServersActivityBadge](https://github.com/Vendicated/Vencord/tree/main/src/plugins/mutedServersActivityBadge) | MutedServersActivityBadge | native | The same. |
| [mutualGroupDMs](https://github.com/Vendicated/Vencord/tree/main/src/plugins/mutualGroupDMs) | MutualGroupDMs | native | In the full profile, above the note, instead of a tab. A click opens the group. Also from the menu. |
| [newGuildSettings](https://github.com/Vendicated/Vencord/tree/main/src/plugins/newGuildSettings) | NewGuildSettings | data | The entry in a server's menu asks first. It doesn't switch on all channels, joining does. |
| [noBlockedMessages](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noBlockedMessages) | NoBlockedMessages | data | Always removes the messages themselves. |
| [noF1](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noF1) | NoF1 | native | F1 can't be recorded as a keybind while it's on. |
| [noMaskedUrlPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noMaskedUrlPaste) | NoMaskedUrlPaste | native | The same. |
| [noMiddleClickPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noMiddleClickPaste) | NoMiddleClickPaste | native | Linux only: Windows and macOS don't paste on a middle click. |
| [noMosaic](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noMosaic) | NoMosaic | native | No setting for videos. |
| [noOnboardingDelay](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noOnboardingDelay) | NoOnboardingDelay | native | The same. |
| [noPendingCount](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noPendingCount) | NoPendingCount | native | Friend requests, and message requests on the Home button; their own row keeps its number. A setting hides the label of an offer next to Nitro too; its number doesn't exist in Phoenix. |
| [noProfileThemes](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noProfileThemes) | NoProfileThemes | data | Removes profile effects too. |
| [noReplyMention](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noReplyMention) | NoReplyMention | native | The same. |
| [noServerEmojis](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noServerEmojis) | NoServerEmojis | native | The same. "The server you're in" goes by its name. |
| [notificationVolume](https://github.com/Vendicated/Vencord/tree/main/src/plugins/notificationVolume) | NotificationVolume | native | The same. |
| noSystemBadge | — | built in | Settings → Notifications → Enable Unread Message Badge. |
| [noTrack](https://github.com/Vendicated/Vencord/blob/main/src/plugins/_core/noTrack.ts) | NoTrack | data | The same, but you can switch it off. |
| [noTypingAnimation](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noTypingAnimation) | NoTypingAnimation | native | The same. |
| [noUnblockToJump](https://github.com/Vendicated/Vencord/tree/main/src/plugins/noUnblockToJump) | NoUnblockToJump | native | The warning for likely spammers stays. |
| [oneko](https://github.com/Vendicated/Vencord/tree/main/src/plugins/oneko) | Oneko | native | oncord's own cat, drawn under menus and dialogs. |
| [onePingPerDM](https://github.com/Vendicated/Vencord/tree/main/src/plugins/onePingPerDM) | OnePingPerDM | data | The same. |
| [openInApp](https://github.com/Vendicated/Vencord/tree/main/src/plugins/openInApp) | OpenInApp | native | The same. |
| [overrideForumDefaults](https://github.com/Vendicated/Vencord/tree/main/src/plugins/overrideForumDefaults) | OverrideForumDefaults | data | The same. |
| [pauseInvitesForever](https://github.com/Vendicated/Vencord/tree/main/src/plugins/pauseInvitesForever) | PauseInvitesForever | data | In the server's menu below Security Actions, after a question. |
| permissionFreeWill | — | not needed | Phoenix never blocks the change this plugin allows. |
| [permissionsViewer](https://github.com/Vendicated/Vencord/tree/main/src/plugins/permissionsViewer) | PermissionsViewer | native | In the small profile, and in a window from the menu of a person or a server. A channel's are in /permissions, or in its menu with a setting. |
| [petpet](https://github.com/Vendicated/Vencord/tree/main/src/plugins/petpet) | petpet | data | /petpet for a person's avatar (their server one too), the address of a picture or a file on your PC, with a size and a speed, saved on your PC. The file isn't uploaded: a window asks for it. oncord's own drawing of the hand. |
| pictureInPicture | — | built in | Settings → Chat → Sticky media playback. |
| [pinDms](https://github.com/Vendicated/Vencord/tree/main/src/plugins/pinDms) | PinDMs | native | Groups with a name and a colour, from the menu of a DM, a group chat or an empty spot in the DM list. A click on the title folds a group. |
| [plainFolderIcon](https://github.com/Vendicated/Vencord/tree/main/src/plugins/plainFolderIcon) | PlainFolderIcon | native | The same. |
| [platformIndicators](https://github.com/Vendicated/Vencord/tree/main/src/plugins/platformIndicators) | PlatformIndicators | native | Drawn next to names; no VR icon. Phoenix draws the phone on a picture for Online only. |
| [previewMessage](https://github.com/Vendicated/Vencord/tree/main/src/plugins/previewMessage) | PreviewMessage | native | The text, and with a setting that is off at first the files waiting in the chat bar: pictures of up to 10 MB are shown, other files are only named. |
| [quickMention](https://github.com/Vendicated/Vencord/tree/main/src/plugins/quickMention) | QuickMention | native | The same. |
| [quickReply](https://github.com/Vendicated/Vencord/tree/main/src/plugins/quickReply) | QuickReply | native | The same. |
| [readAllNotificationsButton](https://github.com/Vendicated/Vencord/tree/main/src/plugins/readAllNotificationsButton) | ReadAllNotifications | native | It asks first. Also in the servers' menus. |
| [relationshipNotifier](https://github.com/Vendicated/Vencord/tree/main/src/plugins/relationshipNotifier) | RelationshipNotifier | data | The same. |
| [replaceGoogleSearch](https://github.com/Vendicated/Vencord/tree/main/src/plugins/replaceGoogleSearch) | ReplaceGoogleSearch | data | For marked text, below "Search with Google" instead of in its place. From the message's menu for all of its text. |
| [replyTimestamp](https://github.com/Vendicated/Vencord/tree/main/src/plugins/replyTimestamp) | ReplyTimestamp | native | The same. |
| [revealAllSpoilers](https://github.com/Vendicated/Vencord/tree/main/src/plugins/revealAllSpoilers) | RevealSpoilers | data | Opens every spoiler; Vencord opens those you Ctrl+click. |
| [reverseImageSearch](https://github.com/Vendicated/Vencord/tree/main/src/plugins/reverseImageSearch) | ReverseImageSearch | data | In a picture's menu, an entry for each engine. |
| [reviewDB](https://github.com/Vendicated/Vencord/tree/main/src/plugins/reviewDB) | ReviewDB | native | Reading only: a button in the small profile and entries in the menus of people and servers open the reviews. Nothing is asked before that, so the button has no faces, and a count only with a setting. Writing, reporting and deleting need a login at ReviewDB: a button opens its website. No notice about new reviews, no badges. |
| [roleColorEverywhere](https://github.com/Vendicated/Vencord/tree/main/src/plugins/roleColorEverywhere) | RoleColorEverywhere | native | Mentions, voice channels, the typing line, role headings, who reacted and who voted; a DM has no roles. The text of messages too, with a setting that is off at first and without Vencord's strength of it. No names in the chat bar. |
| [secretRingTone](https://github.com/Vendicated/Vencord/tree/main/src/plugins/secretRingTone) | SecretRingToneEnabler | native | The same. |
| [sendTimestamps](https://github.com/Vendicated/Vencord/tree/main/src/plugins/sendTimestamps) | SendTimestamps | native | The same, with a month and a text field instead of a date box. The hour starts at the next full one. |
| [serverInfo](https://github.com/Vendicated/Vencord/tree/main/src/plugins/serverInfo) | ServerInfo | native | A dialog, from the server's menu. No lists of friends and blocked people, and no banner. |
| [serverListIndicators](https://github.com/Vendicated/Vencord/tree/main/src/plugins/serverListIndicators) | ServerListIndicators | native | Always between Home and the servers; written "3 online", not in capitals. |
| shikiCodeblocks | — | built in | Phoenix colours code itself, with a copy button. Shiki's themes aren't offered. |
| showAllMessageButtons | — | built in | Phoenix shows every button without Shift, as far as its code tells. |
| [showConnections](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showConnections) | ShowConnections | native | Icons with names in the small profile. No setting for their size or spacing. |
| [showHiddenChannels](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showHiddenChannels) | ShowHiddenChannels | native | Discord keeps most names and roles to itself: those channels show as "No Access". Opening one shows a notice, not a page. |
| [showHiddenThings](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showHiddenThings) | ShowHiddenThings | native | Timeouts are marked in the member list, and in chat while ShowTimeoutDuration is off (that says until when). The rest is in menus. |
| [showMeYourName](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showMeYourName) | ShowMeYourName | native | The second name is grey above messages. In reply previews it's in brackets. Your own messages keep your name. |
| [showTimeoutDuration](https://github.com/Vendicated/Vencord/tree/main/src/plugins/showTimeoutDuration) | ShowTimeoutDuration | native | The time it ends, not a countdown. |
| [silentMessageToggle](https://github.com/Vendicated/Vencord/tree/main/src/plugins/silentMessageToggle) | SilentMessages | native | The same. |
| [silentTyping](https://github.com/Vendicated/Vencord/tree/main/src/plugins/silentTyping) | SilentTyping | native | The same; its button shows from the start. No entry in the menu of the chat bar. |
| sortFriendRequests | — | built in | Phoenix lists the newest first. |
| [spotifyControls](https://github.com/Vendicated/Vencord/tree/main/src/plugins/spotifyControls) | SpotifyControls | native | Same layout. Click or drag in the progress bar. The song, artists and album are links: the right button copies them. The right button on the cover shows the volume slider. The small player has none of these. |
| [spotifyShareCommands](https://github.com/Vendicated/Vencord/tree/main/src/plugins/spotifyShareCommands) | SpotifyShareCommands | data | The same. |
| [stickerPaste](https://github.com/Vendicated/Vencord/tree/main/src/plugins/stickerPaste) | StickerPaste | native | The same. |
| [streamerModeOnStream](https://github.com/Vendicated/Vencord/tree/main/src/plugins/streamerModeOnStream) | StreamerModeOnStream | native | The same. If Streamer Mode was on before, it stays on after the stream. |
| [superReactionTweaks](https://github.com/Vendicated/Vencord/tree/main/src/plugins/superReactionTweaks) | NoSuperReactions | data | The other way round: sends normal reactions. |
| [textReplace](https://github.com/Vendicated/Vencord/tree/main/src/plugins/textReplace) | TextReplace | data | You write the rules in its settings, on one line. No new regex rules. |
| [translate](https://github.com/Vendicated/Vencord/tree/main/src/plugins/translate) | Translate | native | The same button; the translation under the message goes away with the button, not with a link in it. A click on the icon in the chat bar turns the translation of your messages on and off (Vencord: a right-click, its click opens the languages; ours are in the settings). Google only: no DeepL or Kagi. A message already in that language, or one Google broke a mention, link, spoiler or code of, goes out as you wrote it. |
| [typingIndicator](https://github.com/Vendicated/Vencord/tree/main/src/plugins/typingIndicator) | TypingIndicator | native | Pictures of up to three people where there is room, and dots. Voice channels have dots only. |
| [typingTweaks](https://github.com/Vendicated/Vencord/tree/main/src/plugins/typingTweaks) | TypingTweaks | native | The wording. Phoenix draws the line as one piece of text, so no pictures go into it; TypingIndicator has them in the channel list. RoleColorEverywhere has the colours. |
| [unindent](https://github.com/Vendicated/Vencord/tree/main/src/plugins/unindent) | Unindent | data | The same. |
| [unlockedAvatarZoom](https://github.com/Vendicated/Vencord/tree/main/src/plugins/unlockedAvatarZoom) | UnlockedAvatarZoom | native | Up to 4x. |
| [unsuppressEmbeds](https://github.com/Vendicated/Vencord/tree/main/src/plugins/unsuppressEmbeds) | UnsuppressEmbeds | data | In the message's menu; under oncord on someone else's message unless you can manage the server's messages. |
| [userMessagesPronouns](https://github.com/Vendicated/Vencord/tree/main/src/plugins/userMessagesPronouns) | UserMessagesPronouns | native | After the name. |
| [userVoiceShow](https://github.com/Vendicated/Vencord/tree/main/src/plugins/userVoiceShow) | UserVoiceShow | native | In the member list and the full profile, where a click opens the channel, for the voice channels that Discord told Phoenix about, each with a switch. Not next to names in chat: Phoenix keeps a drawn message, so the icon would stay after they left. No tooltip, and no click in the member list. The small profile has Phoenix's own card. |
| [usrbg](https://github.com/Vendicated/Vencord/tree/main/src/plugins/usrbg) | USRBG | data | The same. |
| [validReply](https://github.com/Vendicated/Vencord/tree/main/src/plugins/validReply) | ValidReply | data | Only in the open channel, pins and search results, three for each page. |
| [validUser](https://github.com/Vendicated/Vencord/tree/main/src/plugins/validUser) | ValidUser | data | Looks up one person when the mouse rests on the message, not on the mention itself. |
| [vcDoubleClick](https://github.com/Vendicated/Vencord/tree/main/src/plugins/vcDoubleClick) | VoiceChatDoubleClick | native | The same. |
| [vcNarrator](https://github.com/Vendicated/Vencord/tree/main/src/plugins/vcNarrator) | VcNarrator | data | Uses your system's speech program instead of a browser voice, with a list of its voices and the test buttons. |
| [viewIcons](https://github.com/Vendicated/Vencord/tree/main/src/plugins/viewIcons) | ViewIcons | native | From menus, in a dialog. In a full profile Phoenix opens the avatar itself; a setting, off at first, does that for the banner. A small profile's pictures open the full one. |
| [viewRaw](https://github.com/Vendicated/Vencord/tree/main/src/plugins/viewRaw) | ViewRaw | data | The button shows the data as a file on a message only you see, as Phoenix has no window for it. |
| [voiceDownload](https://github.com/Vendicated/Vencord/tree/main/src/plugins/voiceDownload) | VoiceDownload | data | The button is over the message, not on the player. |
| [voiceMessages](https://github.com/Vendicated/Vencord/tree/main/src/plugins/voiceMessages) | VoiceMessages | native | Sound files up to 20 minutes. Records with your system's microphone, not the one chosen in Discord. Never as a reply. |
| [volumeBooster](https://github.com/Vendicated/Vencord/tree/main/src/plugins/volumeBooster) | VolumeBooster | native | Up to 400%, for people and streams. After a restart. Discord is told 200% at most. |
| [whoReacted](https://github.com/Vendicated/Vencord/tree/main/src/plugins/whoReacted) | WhoReacted | native | At most 40 requests an hour. Asks for 5 people per reaction, not 100, so the limit on people goes by Discord's count. The number after the avatars stops at 99. |
| [xsOverlay](https://github.com/Vendicated/Vencord/tree/main/src/plugins/xsOverlay) | XSOverlay | data | A channel or role named in a message has its name only if oncord knows it. |

## More about some of them

MessageLogger
- Earlier versions are a note below the message, without formatting, so Copy Text copies only the real text. On a Phoenix build
  that can't show notes they are above the new text, and are copied with it.
- The log of one channel can't be cleared by itself, since plugins can't add to a channel's menu.
- Phoenix still offers to edit, reply to, react to or forward a deleted message. oncord stops it on your PC with a notice. `+:emoji:`
  on a deleted message is stopped too, not moved to the one before.
- "Text" as delete style colours the text and links, not embeds. Deleted pictures don't turn grey.
- Collapsing uses Phoenix's folding of blocked messages, so a deleted message next to a blocked one is in the same group.
- A changed setting shows in a message once Phoenix draws its row anew.
- On a Phoenix build the native part doesn't know, deleted messages get a "deleted" line instead.

Chat
- NoReplyMention: ids must match whole. On a Phoenix build the native part doesn't know, the reply is changed when it's sent. The
  bar then still says "@ ON", a ping you turn on by hand is overridden, and "Shift pings" does nothing.
- NoSuperReactions has no setting to make super reactions the default, as that would spend paid ones.
- SendTimestamps: an extra setting allows `<t:18:30>`.
- SilentMessages: `persistState` starts on, so the message may go to any channel. With it off, going to
  another channel resets the switch. If Phoenix still had that channel's messages, oncord notices once you type there.
- SilentTyping: channel ids must match whole. In a narrow chat bar, where Phoenix leaves out GIFs and stickers, its button goes
  too, and SilentMessages' stays.
- TextReplace: regex rules and `onlyIfIncludes` work if they are in settings.json already. Python's regexes differ from
  JavaScript's on a few spaces.
- Unindent changes the text itself, but shows your own messages as you sent them. Code blocks in embeds, search results and pins stay as they are.
- AnonymiseFileNames drops an ending that isn't a real file type.
- ClearURLs comes with its rules instead of downloading them at each start, and leaves the rest of the link as typed.
- FakeNitro always writes the emoji's name, and sends a message completely changed or not at all.

People
- EditUsers: other overrides saved earlier still apply, except the profile frame and tags other than App.
- ShowMeYourName: your own messages keep your name. Streamer mode isn't noticed.
- PlatformIndicators has no tooltips and no phone-shaped status on the avatar. In chat, the icons are those of when the row was
  drawn. Your own name gets icons only if it has a name style.
- PinDMs: at most 8 groups, named in the settings. Your own order is the order you added the DMs in.
- Decor: a change shows the next time Discord sends that person.
- NoProfileThemes removes profile effects too, since Phoenix would otherwise colour the card after the banner.
- RelationshipNotifier: clicking its notice doesn't open the profile.

Your activity and status
- AutoDndWhilePlaying goes by the games Phoenix sends as your activity, so by their names and not their program files. A
  game that Discord doesn't show changes nothing. With DND, messages and calls make no sound and no notification on this PC
  either. Friend requests still show one.
- CustomIdle can't make you idle sooner than Phoenix's own 10 minutes. Picking the status you already had looks like coming back.
  "Exit Idle" is in your own right-click menu, as oncord's banners take no clicks. Whether you're at the PC (`afk`, which
  decides about notifications on your phone) goes out as Phoenix says it.
- CustomRPC: you can't see your own buttons on your profile. A new picture shows a moment late.
- GameActivityToggle is a setting of oncord's own, not Discord's synced one.
- IgnoreActivities can't match a game by its path. Phoenix still shows the activity to you.
- VcNarrator has its own sentences.

Servers and the rest
- NewGuildSettings: a join request that is accepted later changes nothing, since no click of yours comes before it.
- ReadAllNotifications: an extra setting includes DMs. Channels Discord gave no read mark for are left alone.
- NoTrack starts on. Crash reports sent straight to a `sentry.io` host don't pass the proxy.

## Not ported

fixImagesQuality isn't needed, and would make some pictures worse. Phoenix asks for each picture in exactly the pixels it's
drawn with (seen at 125 and 200 %), and the viewer loads the original once you zoom in. We tried two ways to get more, on a
pretend Discord:

- The original in chat works, but Phoenix then shrinks it itself, and roughly: small letters in screenshots break up, photos look
  the same. 21 photos were 43 MB instead of 0.7 MB.
- A lossless copy at the drawn size only differs under a magnifier. How strongly the real Discord compresses we couldn't measure.

spotifyCrack is left out on purpose, because it gets round a paid feature. So do the parts of fakeNitro that unlock something for
real (streams, themes). Sending a link to a picture anyone can open doesn't.

These are only useful in a web page: arRPC.web, betterSettings, betterYoutubeEmbeds, consoleJanitor, consoleShortcuts, crashHandler, devCompanion, f8break, fixCodeblockGap, fixSpotifyEmbeds, noDeepLinks, noDevtoolsWarning, reactErrorDecoder, startupTimings, themeAttributes, vencordToolbox, webContextMenus, webKeybinds, webPWA, webScreenShare, webScreenShareFixes.
