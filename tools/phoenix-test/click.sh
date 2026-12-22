#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Click at X Y in the hidden test copy, wait, and save a screenshot.
#   tools/phoenix-test/click.sh X Y out.png      (X Y = - - to only screenshot)
set -u
T=${ONCORD_TEST_DIR:-$HOME/.cache/oncord/test}
export DISPLAY=$(cat "$T/display")
if [[ $1 != - ]]; then
    xdotool mousemove "$1" "$2"; sleep 0.15
    xdotool mousedown 1; sleep 0.08; xdotool mouseup 1
fi
sleep "${WAIT:-2}"
W=$(xdotool search --onlyvisible --name . | head -1)
magick import -window "$W" "$3"
