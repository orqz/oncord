# Requests oncord makes to Discord by itself

Everything oncord asks Discord for when Phoenix didn't: what starts it, and what keeps it rare. Client mods break Discord's Terms
of Service, and bot-like use of the API is what stands out most, so oncord keeps its own requests few and slow. Phoenix's own
requests only pass through the proxy and aren't listed.

## The rules

Every request goes through `api()` in `core/discord_api.py`, which enforces them. `tests/test_core_safety.py` fails if a
plugin asks Discord another way, is missing below, or if the numbers here aren't the code's. Pictures and files from Discord's
CDN are fetched without your login.

| Rule | How |
| --- | --- |
| Like Phoenix's own | Headers copied from Phoenix's last signed-in request, without the per-request ones (content type and length, context, captcha, audit-log reason). Same host and API version, one kept-alive connection. |
| Never twice | A new connection is opened if Discord closed the kept one, or after `IDLE` = 60 s without a request, 5 s for one that changes something. If it breaks off, a GET is sent once more, anything else only if it didn't leave whole. |
| Overall limit | `BURST` = 3 back to back, then `RATE` = 1 per second, and `ROUTE_GAP` = 1 s between two requests to the same route (as Discord's buckets count them). |
| Obey Discord | 429: wait `retry_after`, on that route or everywhere. `X-RateLimit-Remaining: 0`: wait for the reset. Network errors and 5xx: pause 2, 4, 8 … up to 60 s on that route. 401: nothing more until Phoenix logs in again with a new token. |
| No retry loops | Sent once. If the wait would be longer than 10 s (automatic) or 30 s (yours) it isn't sent, and `api()` returns `429, {"oncord": true, "retry_after": s}`. |
| Few automatic ones | Those no click or setting of yours started: `AUTO_PER_MINUTE` = 20 a minute for all plugins together. Their GETs are cached for `AUTO_CACHE` = 60 s, and one request answers everyone who asks for the same thing at once. |
| No automatic writes | Only GET, unless a click or a setting change made it. The one exception is `POST /applications/<id>/external-assets`, which looks up image ids for an activity. |
| Nothing from plugins that are off | `api()` finds the calling plugin and refuses. |
| Presence | oncord's own updates (op 3, the only thing it sends on the gateway) are never the same twice, and at most one per `PRESENCE_GAP` = 15 s, counting Phoenix's own. |
| Your login stays with Discord | Other services (Decor, USRBG, ReviewDB, DeArrow, Giphy, Last.fm, ListenBrainz, MusicBrainz, Google Translate, oncord.dev, GitHub) get plain headers. Spotify gets Spotify's own token, which Discord hands out for your connected account. |

Events sent with `send_event()` go to Phoenix only. The TLS and HTTP fingerprint isn't Phoenix's: oncord's requests use
Python's HTTP/1.1 client, and Phoenix's own reach Discord through mitmproxy, on the same TLS library.

## Inventory (riskiest first)

Trigger: **join** = you clicked to join a server, **auto** = a gateway event, a loaded
message list, or a timer.

### Automatic, from plugins that are off by default

| Plugin | Trigger | Endpoint | Rate / caching |
| --- | --- | --- | --- |
| BlurNSFW | auto: you open a server channel whose NSFW flag isn't known, or a picture arrives in one | `GET /channels/{c}` (+ its parent for a thread) | Once per channel, kept across restarts in blur-nsfw.json and checked again after a week (a failure: not again for a minute). |
| MessageLinkEmbeds | auto: a message in the open channel links another message, in one of your servers or DMs and not in a channel known to be hidden | `GET /channels/{c}/messages?limit=1&around={m}`, `GET /channels/{c}` if its type is unknown, `GET /users/@me/guilds` (server names) | One at a time, 1.5 s apart, 3 tries, results cached (2000), refusals too; server names at most once a day, with the first link. |
| OverrideForumDefaults | auto: you open a forum (Phoenix asks for its posts); you switch it off: the forums it changed | `GET /channels/{c}` | Each forum once until the proxy restarts, 10 a minute. Nothing when you switch it on. |
| ValidReply | auto: a reply to a message Phoenix couldn't load | `GET /channels/{c}/messages?limit=1&around={m}` | 10 a minute, each message once. The reply waits for it, 1 second at most. |
| WhoReacted | auto: a reaction drawn on screen with nobody known for it | `GET /channels/{c}/messages/{m}/reactions/{emoji}?limit=5&type=0/1`; for a message Phoenix shows from its own cache `GET /channels/{c}/messages?around={m}&limit=50` | Each reaction once until its count in a list changes, none on a message with more than 8 different ones (a setting), and none for what the other settings hide. Somebody reacting asks nothing: the event says who. A click on an avatar opens the profile, and Phoenix asks for that as always. The messages around once per screen. At most 40 wait. No answer: not again for 2 minutes. The global cap (20 automatic a minute) is what really bounds it. Riskiest plugin: a normal client only asks this when you open the reactions popout. |
| VcNarrator | auto: someone joins, leaves or moves and the message has the channel's name in it, or you join a channel, and Discord hasn't sent that channel | through `oncord_guilds`: `GET /channels/{c}` | Once per channel (kept in the shared view). |
| XSOverlay | auto, only while XSOverlay runs: a notification for a channel/server whose name, roles or default notification setting isn't known | through `oncord_guilds`: `GET /channels/{c}`, `GET /guilds/{g}`, `GET /users/@me/guilds` (names) | Once per channel/server (kept in the shared view; a failure: not again for a minute). Avatars come from cdn.discordapp.com without your login, like any image Phoenix shows. |
| MemberCount | auto: you have a server open with its member list, and Discord sent no member count for it within 4 seconds | `GET /guilds/{g}?with_counts=true` | Once per server until the proxy restarts, whatever the answer. Normally never: the counts come with READY and the member list. |
| ForceOwnerCrown | auto: the member list of the server you have open, if no event has named its owner | `GET /guilds/{g}` | Once per server ever: the owner (or "Discord wouldn't show it" after 403/404) is kept in native-owner-crown.txt across restarts. After a refused or failed ask not again for a minute. |
| BetterSessions | auto: READY; with backgroundCheck on, a timer | `GET /auth/sessions` | READY check at most every 10 min; background every `checkInterval` minutes, never under 10; the loop ends when the plugin or backgroundCheck is off. |
| RelationshipNotifier | auto: someone removes you, and their name isn't known; READY with servers that have no name | `find_user()` (`GET /users/{id}/profile` only if never seen); `GET /users/@me/guilds` (`guild_names()`) | Once per event (rare); server names once after READY, at most every 10 min. |
| MentionAvatars | auto: a mention's picture is drawn | the same picture from cdn.discordapp.com that Phoenix would load, without your login | Once per picture and run: the round one is kept. |
| MusicRichPresence | auto: a timer every 16 s polls Last.fm/ListenBrainz (not Discord) | `POST /applications/{id}/external-assets` (cover image id), `GET /oauth2/applications/{id}/assets`; presence op 3 when the track changes | Asset ids cached. A picture that isn't there or was refused: not again for 6 hours, a restart or the switch; no answer: 5 minutes. Presence only when it changes, ≤ 1 per 15 s. The loop ends when the plugin is off. |
| CustomRPC | auto: when a presence with an image is sent | `POST /applications/{id}/external-assets`, `GET /oauth2/applications/{id}/assets` | Once per image key (cached). |
| NewGuildSettings | join: you accept an invite or click Join here | `PATCH /users/@me/guilds/{g}/settings` (1) | Once per server you join. A write, allowed because you just clicked Join. The server menu's "Apply New Server Settings" sends the same once, on the yes to its question (and `GET /users/@me/guilds` if the server's name isn't known). |
| CustomIdle | auto: idle timer; you click Exit Idle | presence op 3 | Once when the timer runs out or you click; only `status` and `since` are changed, never `afk`; ≤ 1 per 15 s. |
| AutoDndWhilePlaying, GameActivityToggle, IgnoreActivities, CustomRPC | edit the presence Phoenix sends; resend it when you change a setting | presence op 3 | Only when it changed, ≤ 1 per 15 s. |

### User-triggered (a click or setting of yours)

| Plugin | Endpoint(s) |
| --- | --- |
| ReadAllNotifications | on the yes to its question: `POST /read-states/ack-bulk`, 100 channels per request (what Discord's own "Mark as read" sends). Nothing is asked for. |
| ValidUser | the message menu's "Show Mention Names": `find_user()`, `GET /users/{id}/profile` for people the proxy hasn't seen, 5 per click, refusals remembered. The mouse resting 300 ms on a message with such a mention asks for one person, never for a message that is only drawn. A click on the mention needs no request of ours: they have a stand-in user, so Phoenix asks for that profile itself. The stand-ins are taken out of its member requests (op 8) |
| UserVoiceShow | through `oncord_guilds`: `GET /channels/{c}` and `GET /users/@me/guilds` when the channel's / server's name isn't known |
| ExpressionManager | the message menu's "Clone Emojis Into This Server", the emoji menu's "Clone This Emoji": `GET` a message, `GET /channels/{c}` and `GET /guilds/{g}/emojis` (to skip emojis the server has), `GET /users/@me/guilds` if the server's name isn't known. On the yes to its question: `POST /guilds/{g}/emojis` (one per emoji named in the question, 10 at most, spaced by the limiter) |
| FavoriteEmojiFirst | `GET /users/@me/settings-proto/2` (what Phoenix sends when the emoji picker opens), once, when you switch it on and the proxy doesn't know your favourites. When you switch it off, only if an older oncord left scores behind; at most every 30 s until it worked |
| VoiceMessages | on a click on Send in its window: `POST /channels/{c}/attachments` (a place to upload to), a `PUT` of the recording or the sound file you chose to the address Discord gives (its storage service, without your login), then `POST /channels/{c}/messages` with the voice message flag. Once each. Choosing a file and listening to it asks nothing. Its entry in the menu shows only where Phoenix says you may send voice messages |
| AddAttachments | on the yes to its question: `GET /channels/{c}/messages?limit=1&around={m}`, `POST /channels/{c}/attachments` (an upload address per file, where Discord refuses what is too large), then each file to its address, which is Discord's storage at Google and gets no login, and `PATCH /channels/{c}/messages/{m}` (attachments) |
| UnsuppressEmbeds | `GET` the message, `PATCH /channels/{c}/messages/{m}` (flags) |
| FriendInvites | on a click on its menu entries: `POST /users/@me/invites`, `GET /users/@me/invites`, `DELETE /users/@me/invites` |
| ShowHiddenChannels | through `oncord_guilds`, on a click on a hidden channel or "Hidden Channels" in the server's menu: the server's roles or name if they aren't known |
| PauseInvitesForever | `GET /users/@me/guilds` for the question, only if the server's name isn't known. On the yes, or "Allow Invites Again": `GET /guilds/{g}`, `PATCH /guilds/{g}` (features) |
| SpotifyControls | `GET /users/@me/connections`, `GET …/spotify/{id}/access-token` (cached 50 min), then api.spotify.com, on a click only: the state before and after a button, one `PUT …/seek` when you let go of the progress bar, one `GET /v1/tracks/{id}` for the first click on a song's album or artist. The cover comes from i.scdn.co, Spotify's picture server |
| SpotifyShareCommands (`.album`, `.artist` sent while the activity has no ids) | through SpotifyControls' token: `GET /users/@me/connections`, `GET …/spotify/{id}/access-token` (cached 50 min), then `GET api.spotify.com/v1/tracks/{id}`, once per track (remembered) |
| ShowConnections, PermissionsViewer, UserVoiceShow, MutualGroupDMs | in a profile nothing: they add to the answer Phoenix asks for when a profile opens, from what the gateway sent. Only the button "Show Permissions", there when the proxy doesn't know the server's roles, asks `GET /guilds/{g}` |
| PermissionsViewer, ServerInfo, MemberCount, ViewIcons, ShowConnections, ShowHiddenThings, BiggerStreamPreview, JumpToTop, ViewRaw, PetPet | reads only (their menu entries): `GET /guilds/{g}[?with_counts]`, `/guilds/{g}/members/{u}`, `/channels/{c}`, `/users/{u}/profile` (through `find_user()` / `fetch_profile()`), `/streams/{key}/preview`, `/channels/{c}/messages?after=0&limit=1`, `/guilds/{g}/roles`. BiggerStreamPreview then loads the picture from the address Discord gave, once per click, for Discord's viewer. ServerInfo asks for the owner's profile only if the proxy hasn't seen them |
| JumpToTop | its button: one per click, and Phoenix sends it itself: `GET /channels/{c}/messages?limit=30&around={c}`, as its own Jump To Top does. Nothing to draw the button. |
| ReviewDB | to Discord nothing. To `manti.vendicated.dev`, one GET per page of reviews with the person's or server's ID, when you open the reviews; the answer is used again for 5 minutes. With "Count in profiles" (off at first) also one each time Discord loads a profile, which it does for a person's menu too. Phoenix loads the reviewers' pictures from Discord's CDN. "Write a Review" opens the website in your browser. |
| AccountPanelServerProfile | nothing itself: Phoenix asks for your profile, as when you click your name in a chat. |
| CopyEmojiMarkdown, CopyFileContents, HideMedia, ImageFilename, ReplaceGoogleSearch, ReverseImageSearch, Translate, VoiceDownload | `GET /channels/{c}/messages?limit=1&around={m}` (the message whose button or menu entry you clicked). ReverseImageSearch in a picture's menu and ReplaceGoogleSearch on marked text ask nothing. HideMedia also `GET /channels/{c}` if the message doesn't name its server |

### Core

| What | Trigger | Endpoint |
| --- | --- | --- |
| `guild_names()` | used by MessageLinkEmbeds / RelationshipNotifier / `oncord_guilds.guild_name` | `GET /users/@me/guilds`, at most every 10 min (a failure: not again for a minute) |
| `find_user()` (core/discord_users.py) | PetPet, ValidUser, RelationshipNotifier, ViewIcons, ServerInfo: a person by id | none for anyone the proxy has seen (READY's own user and users, gateway events, message lists, member lists, friends, DMs, profiles); else `GET /users/{id}/profile[?guild_id={g}]` as Phoenix asks it, within the plugin's limits. Never `GET /users/{id}`: Discord answers 403 to user accounts, even for your own id. |
| `oncord_guilds` (shared server view) | built from gateway events only; asks only when a plugin passes `ask=True` (counted as that plugin's request, refused if it's off) | `GET /guilds/{g}`, `GET /guilds/{g}/channels`, `GET /channels/{c}`, each at most once a minute per id |
| `resend_presence()` | a presence plugin switched or its setting changed | gateway op 3 (see Presence above) |
| Updater | timer | GitHub releases only, never Discord |

## For plugin authors

- Use only `oncord_api.api()`, and never send `API_HEADERS` or the login to anyone else.
- Don't retry in a loop. Ask again the next time you need it.
- Anything that changes something comes from a click or a setting. For a thread it starts:
  `threading.Thread(target=user_action(fn))`.
- Work in the background is slow (minutes, not seconds), cached, limited, and stops when the plugin is off.
