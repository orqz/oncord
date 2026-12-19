#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
HOST=${ONCORD_DEPLOY_HOST:-$(cat "${XDG_CONFIG_HOME:-$HOME/.config}/oncord/deploy-host" 2>/dev/null || true)}
[[ -n "$HOST" ]] || { echo "set ONCORD_DEPLOY_HOST or ~/.config/oncord/deploy-host" >&2; exit 1; }
rsync -a --delete --exclude CNAME site/ "$HOST:/var/www/oncord.dev/"
echo "deployed to https://oncord.dev"
