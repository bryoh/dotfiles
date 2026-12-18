#!/bin/sh
if playerctl status >/dev/null 2>&1; then
    playerctl metadata --format '  {{artist}} — {{title}}' 2>/dev/null | tr -d '%'
else
    printf '\n'
fi
