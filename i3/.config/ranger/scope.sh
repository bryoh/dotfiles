#!/bin/sh
# Ranger gives us the path, preview width, height, cache path and image toggle.
path=$1
width=$2
height=$3
cache=$4
images=$5
[ -f "$path" ] && [ -r "$path" ] || exit 1
mime=$(file --mime-type -Lb -- "$path") || exit 1

# Keep previews bounded, especially when jumping through large directories.
trim() { head -c 262144 | head -n 200; }
# Symbol previews work inside tmux and WSLg without an X11 image overlay.
case "$mime" in
    image/svg+xml) ;;
    image/*)
        if command -v chafa >/dev/null; then
            chafa --format=symbols --size="${width}x${height}" -- "$path" && exit 5
        fi ;;
esac

if [ "$images" = True ]; then
    case "$mime" in
        image/svg+xml) ;;  # Show the XML without running a converter.
        image/*) exit 7 ;;
        video/*)
            if command -v ffmpegthumbnailer >/dev/null &&
                timeout 6 ffmpegthumbnailer -i "$path" -o "$cache" -s 720 2>/dev/null; then
                exit 6
            fi ;;
    esac
fi

case "$mime" in
    application/pdf)
        pdftotext -l 10 -nopgbrk -q "$path" - | trim | fmt -s -w "$width"
        exit 0 ;;
    text/html|application/xhtml+xml)
        head -c 262144 -- "$path" | w3m -T text/html -dump -cols "$width" | trim
        exit 0 ;;
    text/*|*/xml|*+xml|application/json|*+json|application/javascript)
        if command -v bat >/dev/null; then
            bat --no-config --paging=never --color=always --style=plain --line-range=:200 -- "$path" | trim
        elif command -v highlight >/dev/null; then
            highlight --out-format=xterm256 --force -- "$path" | trim
        else
            exit 2
        fi
        exit 5 ;;
esac

ext=$(printf '%s' "${path##*.}" | tr '[:upper:]' '[:lower:]')
case "$ext" in
    7z|bz|bz2|cab|cpio|deb|gz|iso|jar|lz|lzma|rar|rpm|tar|tbz|tbz2|tgz|txz|xz|zip|zst)
        timeout 6 als -- "$path" 2>/dev/null | trim
        exit 0 ;;
    odt|ods|odp|sxw)
        if command -v odt2txt >/dev/null; then
            odt2txt "$path" | trim
            exit 5
        fi ;;
    torrent)
        if command -v transmission-show >/dev/null; then
            transmission-show "$path" | trim
            exit 5
        fi ;;
esac

file -Lb -- "$path" | trim
exit 5
