<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# oncord Badges

Every oncord downloads the whole list from [oncord.dev/badges.json](https://oncord.dev/badges.json) at start and every 4 hours, so
nobody's id is sent anywhere. The list and the icons are kept in `~/.local/share/oncord/` and work offline.

To give someone a badge, add a line with their Discord user id to `site/badges.json` and deploy the site
(`tools/deploy-site.sh`):

    "123456789012345678": [{"id": "oncord-contributor", "description": "oncord contributor", "icon": "oncord-contributor-8"}]

`icon` is the name of a file in `site/badges/`, without `.png`. `tools/make-images.py` draws the ones for `oncord-dev` and
`oncord-contributor`. Phoenix keeps badge icons by name, so a changed icon needs a new name, and it shows only the first frame of
an animated one.

Port of Vencord's [BadgeAPI](https://github.com/Vendicated/Vencord/tree/main/src/plugins/_api/badges).
