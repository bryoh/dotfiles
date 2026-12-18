#!/bin/sh
# Compatibility entry point. Keep all platforms on the same version lock.
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
if [ "${1:-}" = --install-apt-deps ]; then
    shift
    sudo apt-get update
    sudo apt-get install -y --no-install-recommends build-essential bison pkg-config \
        libevent-dev libncurses-dev ca-certificates curl git python3 stow tar xz-utils zsh
fi
exec "$repo/stow-dotfiles" "$@"
