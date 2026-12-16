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
check_modules() {
    PYTHONPATH="$root/generator" python3 - "$root/generator/qt612/profile.json" "$qt" "$version" "$1" <<'PY'
import json
from pathlib import Path
import re
import subprocess
import sys
import qt_targets

profile, qt, version, mode = sys.argv[1:]
unavailable = qt_targets.target(version)['unavailable_modules']
missing = {}
for module in json.loads(Path(profile).read_text())['qt_modules']:
    if module in unavailable:
        continue
    if mode == 'headers':
        if not (qt_targets.header_dir(qt, module) / module).is_file():
            print(module)
    else:
        library = Path(qt) / 'lib' / ('libQt6' + module[2:] + '.so.6')
        output = subprocess.check_output(['ldd', library], text=True)
        for soname in re.findall(r'^\s*(\S+) => not found$', output, re.M):
            missing.setdefault(soname, []).append(module)
if missing:
    for soname, modules in sorted(missing.items()):
        print(f'{soname} is required by {", ".join(modules)}', file=sys.stderr)
    raise SystemExit('Install the missing Qt runtime dependencies before generating the binding')
PY
}
missing="$(check_modules headers)"
# macOS signs installer payloads after producing its SPDX file hashes.
# Retain the checked archives used for this kit for the release audit.
install=("$aqt" install-qt "$host" desktop "$version" "$arch" --outputdir "$output")
if [[ -n "${BQT_QT_ARCHIVES:-}" ]]; then
    mkdir -p "$BQT_QT_ARCHIVES"
    install+=(--keep --archive-dest "$BQT_QT_ARCHIVES")
fi
if [[ -n "$missing" || -n "${BQT_QT_ARCHIVES:-}" ]]; then
    archives=(qtbase qtdeclarative qtsvg qttools)
    [[ "$host" == mac ]] || archives+=(icu)
    modules=(qt3d qtcharts qtconnectivity qtdatavis3d qtgraphs qthttpserver qtlocation
        qtmultimedia qtnetworkauth qtpdf qtpositioning qtquick3d qtquicktimeline qtremoteobjects
        qtscxml qtsensors qtserialbus qtserialport qtshadertools qtspeech qtwebchannel qtwebengine
        qtwebsockets qtwebview)
    [[ "$version" == 6.10.3 ]] || modules+=(qtcanvaspainter)
    "${install[@]}" --archives "${archives[@]}" --modules "${modules[@]}"
    missing="$(check_modules headers)"
    if [[ -n "$missing" ]]; then
        printf 'The Qt %s %s kit is missing required module headers:\n%s\n' "$version" "$arch" "$missing" >&2
        exit 1
    fi
fi
# Quick3D's asset importer also links QuickTimeline, which has no PySide module.
if [[ ! -f "$qt/lib/libQt6QuickTimeline.so.6" && ! -e "$qt/lib/QtQuickTimeline.framework" ]]; then
    "${install[@]}" --noarchives --modules qtquicktimeline
fi
if [[ "$host" == linux* ]]; then
    check_modules dependencies
fi
