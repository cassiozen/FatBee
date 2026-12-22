#!/bin/sh
# Rebuild the matched PCB, faceplate and tray. All paths are relative to the repository.
set -eu
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
unset PYTHONOPTIMIZE

if [ "$(uname -s)" = Darwin ]; then
    app=${KICAD:-"$HOME/Applications/KiCad/KiCad.app/Contents"}
    [ -d "$app" ] || app=/Applications/KiCad/KiCad.app/Contents
    export PATH="$app/MacOS:$PATH"
    export KICAD_SHARE="${KICAD_SHARE:-$app/SharedSupport}"
    py=${KICAD_PYTHON:-"$app/Frameworks/Python.framework/Versions/Current/bin/python3"}
else
    export KICAD_SHARE="${KICAD_SHARE:-/usr/share/kicad}"
    py=${KICAD_PYTHON:-python3}
fi

command -v uv >/dev/null || { echo "Install uv to run the mechanical generators." >&2; exit 1; }
case "$(kicad-cli version)" in
    10.*) ;;
    *) echo "KiCad 10 with its standard libraries is required." >&2; exit 1 ;;
esac
"$py" -c 'import pcbnew, numpy; assert pcbnew.GetBuildVersion().startswith("10.")'

# ERC/DRC need both library tables, even on a machine that has never opened KiCad.
if [ -z "${KICAD_CONFIG_HOME:-}" ]; then
    config=$(mktemp -d)
    trap 'rm -rf "$config"' EXIT
    export KICAD_CONFIG_HOME="$config"
    mkdir -p "$config/10.0"
    cp "$KICAD_SHARE/template/sym-lib-table" "$KICAD_SHARE/template/fp-lib-table" "$config/10.0/"
fi

uv run --python 3.11 gen/build_plate.py
"$py" gen/ebyte.py
"$py" gen/build_sch.py
"$py" gen/build_pcb.py
"$py" gen/checks.py
"$py" gen/build_fab.py
uv run --python 3.11 gen/build_tray.py
uv run --python 3.11 gen/check_reliefs.py
uv run --python 3.11 gen/battery_fit.py
