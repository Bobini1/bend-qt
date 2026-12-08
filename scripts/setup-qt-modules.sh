#!/usr/bin/env bash
# Install and check the complete Qt development kit selected by the binding profile.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
aqt="${1:?expected aqt executable}"
host="${2:?expected aqt host}"
arch="${3:?expected aqt architecture}"
qt="${4:?expected Qt kit prefix}"
version="$(basename "$(dirname "$qt")")"
output="$(dirname "$(dirname "$qt")")"
missing_modules() {
    PYTHONPATH="$root/generator" python3 - "$root/generator/qt612/profile.json" "$qt" "$version" <<'PY'
import json
from pathlib import Path
import sys
import qt_targets

profile, qt, version = sys.argv[1:]
unavailable = qt_targets.target(version)['unavailable_modules']
for module in json.loads(Path(profile).read_text())['qt_modules']:
    if module not in unavailable and not (qt_targets.header_dir(qt, module) / module).is_file():
        print(module)
PY
}
missing="$(missing_modules)"
if [[ -n "$missing" ]]; then
    archives=(qtbase qtdeclarative qtsvg qttools)
    [[ "$host" == mac ]] || archives+=(icu)
    modules=(qt3d qtcharts qtconnectivity qtdatavis3d qtgraphs qthttpserver qtlocation
        qtmultimedia qtnetworkauth qtpdf qtpositioning qtquick3d qtquicktimeline qtremoteobjects
        qtscxml qtsensors qtserialbus qtserialport qtshadertools qtspeech qtwebchannel qtwebengine
        qtwebsockets qtwebview)
    [[ "$version" == 6.10.3 ]] || modules+=(qtcanvaspainter)
    "$aqt" install-qt "$host" desktop "$version" "$arch" --outputdir "$output" \
        --archives "${archives[@]}" --modules "${modules[@]}"
    missing="$(missing_modules)"
    if [[ -n "$missing" ]]; then
        printf 'The Qt %s %s kit is missing required module headers:\n%s\n' "$version" "$arch" "$missing" >&2
        exit 1
    fi
fi
# Quick3D's asset importer also links QuickTimeline, which has no PySide module.
if [[ ! -f "$qt/lib/libQt6QuickTimeline.so.6" && ! -e "$qt/lib/QtQuickTimeline.framework" ]]; then
    "$aqt" install-qt "$host" desktop "$version" "$arch" --outputdir "$output" \
        --noarchives --modules qtquicktimeline
fi
