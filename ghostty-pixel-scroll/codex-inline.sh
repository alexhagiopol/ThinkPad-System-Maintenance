#!/usr/bin/env bash
set -euo pipefail
exec "$HOME/.codex/packages/standalone/current/bin/codex" \
    --config 'tui.alternate_screen="never"' "$@"
