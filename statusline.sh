#!/bin/bash
# Compatibility entry point for checkouts made before the client directories.
dir=${BASH_SOURCE[0]%/*}
[[ $dir != "${BASH_SOURCE[0]}" ]] || dir=.
exec "$BASH" "$dir/claude-code/statusline.sh"
