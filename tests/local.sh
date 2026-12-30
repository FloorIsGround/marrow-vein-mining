#!/usr/bin/env bash
# Run a clean single-player scenario without a Fleet installation.
set -euo pipefail
umask 077
if [[ $# != 3 || ! $1 =~ ^(behavior|library|table|chunks)$ ]]; then
    echo "Usage: bash tests/local.sh {behavior|library|table|chunks} /path/to/vein-mining.clot /new/output" >&2
    exit 2
fi
: "${MARROW_RUNTIME:?Set MARROW_RUNTIME to the Marrow 0.3.26 installation directory}"
runtime="$(realpath "$MARROW_RUNTIME")"
root="$(cd "$(dirname "$0")/.." && pwd)"
name="$1"
mod="$(realpath "$2")"
out="$(realpath -m "$3")"
game=()
if [[ -n "${MARROW_GAMES:-}" ]]; then
    game=(--marrow-games "$(realpath "$MARROW_GAMES")")
else
    : "${PRISM_ROOT:?Set MARROW_GAMES or PRISM_ROOT to a game installation with Minecraft 26.4.1}"
    game=(--prism "$(realpath "$PRISM_ROOT")")
fi
[[ "$("$runtime/bin/marrow" --version)" == "marrow 0.3.26" ]] || exit 2
python3 "$root/tests/fleet.py" "$name" --generate-only --hosts local --mod "$mod" --output "$out"
run="$out/local"
mkdir -p "$run/tmp"
export TMPDIR="$run/tmp" TEMP="$run/tmp" TMP="$run/tmp"
cd "$run"
"$runtime/bin/marrow" mc-driver "${game[@]}" --mc 26.4.1 --java "$(command -v java)" \
    --dll "$runtime/lib/libmarrow.so" --agent-jar "$runtime/lib/marrow-agent-core.jar" --agent-port 0 \
    --clot "$mod" --scenario "$out/$name.json.txt" --out-dir "$run/logs" --timeout-sec 600 \
    --headless --width 1280 --height 720 --keep-gamedir --strict-input --strict-logs --json >result.json
python3 "$root/tests/verify.py" --local "$out"
