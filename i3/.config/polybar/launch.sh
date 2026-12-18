#!/bin/sh
set -eu
mkdir -p "$HOME/.cache"
exec polybar -c "$HOME/.config/polybar/config.ini" bar1 >"$HOME/.cache/polybar.log" 2>&1
