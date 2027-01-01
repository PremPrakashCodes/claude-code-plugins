#!/usr/bin/env bash
# Run one setup or configuration step of the status-line HUD.
#
# Usage:  hud.sh install            install the runtime
#         hud.sh STEP [OPTIONS]     any step of src/manage.py; see hud.sh --help
#
# Uses the installed runtime's Python when there is one, so uv alone is enough.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [ "${1:-}" = "install" ]; then
  case "$(uname -s)" in
    MINGW* | MSYS* | CYGWIN*)
      exec powershell.exe -NoProfile -ExecutionPolicy Bypass \
        -File "$(cygpath -w "$SCRIPT_DIR/install.ps1")" -PluginSrc "$(cygpath -w "$ROOT")"
      ;;
  esac
  exec bash "$SCRIPT_DIR/install.sh" "$ROOT"
fi

VENV="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins/status-line/.venv"
for python in "$VENV/bin/python" "$VENV/Scripts/python.exe" python3 python; do
  if command -v "$python" >/dev/null 2>&1 && "$python" -c "" >/dev/null 2>&1; then
    exec "$python" "$ROOT/src/manage.py" "$@"
  fi
done
echo "No Python found. Install Python 3.8+ or uv, then run /status-line:setup." >&2
exit 1
