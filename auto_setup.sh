#!/bin/sh
# Compatibility entry point for older checkout instructions.
exec "$(dirname "$0")/auto_setup_minimal.sh" "$@"
