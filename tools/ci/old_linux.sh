#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# old_linux.sh FOLDER...: does everything in there run on the oldest Linux that Phoenix runs on (glibc 2.35: Ubuntu 22.04,
# Debian 12)? Names what doesn't.
set -euo pipefail
OLDEST=2.35
newer=0 seen=0
while IFS= read -r -d '' file; do
    needs=$(readelf --version-info --wide "$file" 2>/dev/null | grep -o 'Name: GLIBC_2\.[0-9]*' | sed 's/.*_//' | sort -V | tail -1 || true)
    [ -n "$needs" ] || continue
    seen=$((seen + 1))
    if [ "$(printf '%s\n' "$needs" $OLDEST | sort -V | tail -1)" != $OLDEST ]; then
        echo "$file needs glibc $needs" >&2
        newer=1
    fi
done < <(find "$@" -type f \( -name '*.so*' -o -path '*/bin/*' \) -print0)
[ "$seen" -gt 0 ] || { echo "no programs in $*" >&2; exit 1; }
echo "$seen files, all run on glibc $OLDEST: $([ $newer = 0 ] && echo yes || echo no)"
exit $newer
