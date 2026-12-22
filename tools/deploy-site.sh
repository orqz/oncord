#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Upload site/ to the server that hosts oncord.dev (nginx, /var/www/oncord.dev).
# The server's name isn't in the repo: set ONCORD_DEPLOY_HOST (e.g. root@your-server)
# or put it in ~/.config/oncord/deploy-host.
set -euo pipefail
cd "$(dirname "$0")/.."
HOST=${ONCORD_DEPLOY_HOST:-$(cat "${XDG_CONFIG_HOME:-$HOME/.config}/oncord/deploy-host" 2>/dev/null || true)}
[[ -n "$HOST" ]] || { echo "set ONCORD_DEPLOY_HOST or ~/.config/oncord/deploy-host" >&2; exit 1; }
rsync -a --delete --exclude CNAME site/ "$HOST:/var/www/oncord.dev/"
echo "deployed to https://oncord.dev"
