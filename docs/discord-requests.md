# Requests oncord makes to Discord by itself

Everything oncord asks Discord for when Phoenix didn't, and what keeps it rare. Client mods break Discord's Terms of Service,
and bot-like use of the API is what stands out most, so oncord keeps its own requests few and slow.

## The rules

Every request goes through `api()` in `core/discord_api.py`, which enforces them. `tests/test_core_safety.py` fails if a
plugin asks Discord another way, is missing below, or if the numbers here aren't the code's.

| Rule | How |
| --- | --- |
| Like Phoenix's own | Headers copied from Phoenix's last signed-in request. Same host and API version, one kept-alive connection. |
| Overall limit | `BURST` = 3 back to back, then `RATE` = 1 per second, and `ROUTE_GAP` = 1 s between two requests to the same route. |
| Obey Discord | When Discord says wait, oncord waits. After network errors it pauses for 2, 4, 8 … up to 60 s on that route. After a 401 it asks nothing until Phoenix logs in again. |
| No retry loops | Sent once. If the wait would be longer than 10 s (automatic) or 30 s (yours) it isn't sent, and `api()` returns `429, {"oncord": true, "retry_after": s}`. |
| Few automatic ones | Those no click or setting of yours started: `AUTO_PER_MINUTE` = 20 a minute for all plugins together. Their GETs are cached for `AUTO_CACHE` = 60 s. |
| No automatic writes | Only GET, unless a click or a setting change made it. The one exception is `POST /applications/<id>/external-assets`, which looks up image ids for an activity. |
| Nothing from plugins that are off | `api()` finds the calling plugin and refuses. |
| Presence | oncord's own updates (op 3, the only thing it sends on the gateway) are never the same twice, and at most one per `PRESENCE_GAP` = 15 s, counting Phoenix's own. |
| Your login stays with Discord | Other services (Decor, USRBG, ReviewDB, DeArrow, Giphy, Last.fm, ListenBrainz, MusicBrainz, Google Translate, oncord.dev, GitHub) get plain headers. Spotify gets Spotify's own token, which Discord hands out for your connected account. |

Events sent with `send_event()` go to Phoenix only. oncord's requests don't look exactly like Phoenix's to Discord's servers: they
use Python's HTTP client.

## Inventory (riskiest first)

### Automatic, from plugins that are off by default

| Plugin | When | Asks for | How often |
| --- | --- | --- | --- |
| WhoReacted | a reaction with nobody known for it is on screen | `GET /channels/{c}/messages/{m}/reactions/{emoji}`, or once per screen the messages around | Each reaction once until its count changes, none on a message with more than 8 different ones (a setting). The overall limit (20 automatic a minute) is what really bounds it. Riskiest plugin: a normal client only asks this when you open the list of reactions. |
| MessageLinkEmbeds | a message in the open channel links another message in one of your servers or DMs | that message, its channel's type, `GET /users/@me/guilds` | One at a time, 1.5 s apart, 3 tries, answers kept. Server names at most once a day. |
| BlurNSFW | you open a channel, or a picture arrives in one, and its NSFW flag isn't known | `GET /channels/{c}` | Once per channel, checked again after a week. |
| OverrideForumDefaults | you open a forum, or switch the plugin off | `GET /channels/{c}` | Each forum once until oncord restarts, 10 a minute. |
| ValidReply | a reply to a message Phoenix couldn't load | that message | 10 a minute, each message once. |
| VcNarrator | someone joins, leaves or moves, and the channel's name isn't known | `GET /channels/{c}` | Once per channel. |
| XSOverlay | a notification, only while XSOverlay runs | the channel's or server's name, roles and notification setting | Once per channel or server. |
| MemberCount | a server is open and Discord sent no member count within 4 seconds | `GET /guilds/{g}?with_counts=true` | Once per server until oncord restarts. Normally never. |
| ForceOwnerCrown | a server's member list, if its owner isn't known | `GET /guilds/{g}` | Once per server ever. |
| BetterSessions | you connect; with backgroundCheck on, a timer | `GET /auth/sessions` | When you connect at most every 10 min, the timer never under 10. |
| RelationshipNotifier | someone removes you and their name isn't known; you connect | a profile, `GET /users/@me/guilds` | Once per event; server names at most every 10 min. |
| MentionAvatars | a mention's picture is drawn | the picture, without your login | Once per picture. |
| MusicRichPresence, CustomRPC | an activity with a picture | `POST /applications/{id}/external-assets`, `GET /oauth2/applications/{id}/assets` | Once per picture. One that was refused: not again for 6 hours. |
| NewGuildSettings | you join a server | `PATCH /users/@me/guilds/{g}/settings` | Once per server you join. A write, allowed because you just clicked Join. |
| CustomIdle, AutoDndWhilePlaying, GameActivityToggle, IgnoreActivities | your status or activity changes | nothing; they change the presence Phoenix sends | At most one per 15 s. |

### On a click or setting of yours

| Plugin | Asks for |
| --- | --- |
| ReadAllNotifications | on the yes to its question: `POST /read-states/ack-bulk`, 100 channels per request |
| ExpressionManager | the message, the server's emojis, your servers' names. On the yes to its question: `POST /guilds/{g}/emojis`, 10 at most. For a sticker: the sticker, and `POST /guilds/{g}/stickers` |
| GreetStickerPicker | on a click in its Greet menu: `POST /channels/{c}/greet`, as the wave button |
| VoiceMessages | on Send: an upload address, the upload (without your login) and `POST /channels/{c}/messages`, once each |
| AddAttachments | on the yes to its question: the message, an upload address per file, the uploads (without your login) and `PATCH /channels/{c}/messages/{m}` |
| UnsuppressEmbeds | `GET` the message, `PATCH /channels/{c}/messages/{m}` |
| CustomCommands, SpotifyShareCommands | on their "/" command: `POST /channels/{c}/messages`, once |
| FriendInvites | `POST`, `GET` or `DELETE /users/@me/invites` |
| PauseInvitesForever | the server's name. On the yes, or "Allow Invites Again": `GET` and `PATCH /guilds/{g}` |
| ValidUser | the profiles of people oncord hasn't seen, 5 per click. The mouse resting on a message with such a mention asks for one |
| FavoriteEmojiFirst | `GET /users/@me/settings-proto/2`, once, when you switch it on and your favourites aren't known |
| SpotifyControls, SpotifyShareCommands | `GET /users/@me/connections` and an access token for your Spotify account (kept 50 min), then api.spotify.com |
| ReviewDB | to Discord nothing. To `manti.vendicated.dev` the person's or server's ID, when you open the reviews. With "Count in profiles" (off at first) also each time a profile loads |
| JumpToTop | its button: the first messages of the channel, sent by Phoenix itself |
| UserVoiceShow, ShowHiddenChannels | a channel's or server's name, or a server's roles, if they aren't known |
| PermissionsViewer, ServerInfo, MemberCount, ViewIcons, ShowConnections, MutualGroupDMs, ShowHiddenThings, BiggerStreamPreview, ViewRaw, PetPet | from their menu entries, and only reading: the server, member, channel, profile, stream picture or roles they show |
| CopyEmojiMarkdown, CopyFileContents, HideMedia, ImageFilename, ReplaceGoogleSearch, ReverseImageSearch, Translate, VoiceDownload | the message whose button or menu entry you clicked |
| AccountPanelServerProfile | nothing itself: Phoenix asks for your profile, as when you click your name in a chat |

### Core

| What | Asks for |
| --- | --- |
| `guild_names()` | `GET /users/@me/guilds`, at most every 10 min |
| `find_user()` | nothing for anyone oncord has seen; else `GET /users/{id}/profile`, as Phoenix asks it |
| `oncord_guilds` | nothing by itself. When a plugin passes `ask=True`: the server, its channels or a channel, each at most once a minute |
| Updater | GitHub only, never Discord |

## For plugin authors

- Use only `oncord_api.api()`, and never send `API_HEADERS` or the login to anyone else.
- Don't retry in a loop. Ask again the next time you need it.
- Anything that changes something comes from a click or a setting. For a thread it starts:
  `threading.Thread(target=user_action(fn))`.
- Work in the background is slow (minutes, not seconds), cached, limited, and stops when the plugin is off.
