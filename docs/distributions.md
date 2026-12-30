# Qt package distributions

## Native targets

Choose the package for the OS and CPU where the executable will run. Each package
has its own Hub content ID and bundles the Qt 6.12.0 libraries, plugins and QML
files for that target. The host supplies system libraries and graphics drivers.

| Target | CI runner | Generated directory |
| --- | --- | --- |
| Linux x86-64 | `ubuntu-24.04` | `qt612` |
| Linux ARM64 | `ubuntu-24.04-arm` | `qt612-linux-arm64` |
| macOS Intel | `macos-26` (Rosetta build), `macos-26-intel` (consumer) | `qt612-macos-x86_64` |
| macOS Apple Silicon | `macos-26` | `qt612-macos-arm64` |

Build with Bend 2.0.40 and `bend main.bend -o app`. Qt 6.10.3 and 6.11.3 packages also
bundle Qt on Linux x86-64. [Package guide and timer example](../packages/README.md)

## Runtime selection

A timer built with `QCoreApplication` leaves Widgets out of the executable. Using
`QPushButton` brings Widgets and its dependencies into the build. Bend finds those
dependencies in the types and calls your program uses. If a module appears only in QML,
load it explicitly. For example, call `Qt.Modules.Multimedia.load()` before loading a
QML file that imports `QtMultimedia`. The profile lists the modules in each group.
[Qt 6.12 profile](../generator/qt612/profile.json)

Core-only programs omit optional GPL module groups. If your program uses Graphs
or Charts, that module’s license applies. The runtime planner checks library,
plugin and QML dependencies against the kit's SPDX software bill of materials.
Standalone tools such as `qsb` have their own licensing terms. The binding glue
uses MIT. To distribute under a commercial Qt license, build the package with
the licensee's commercial Qt files.
[Qt licensing](https://doc.qt.io/qt-6/licensing.html) ·
[Qt GPL exception](https://doc.qt.io/qt-6/qt-gpl-exception-1-0.html)

## Versioning

Package versions use `Qt-major.Qt-minor.Qt-patch.binding-revision`. For example, a binding
fix for Qt 6.12.0 increments the last component of `6.12.0.1`. Each Qt release has its own
pinned PySide sources and generated API. Canvas Painter first appears in the 6.11 profile.
The 6.10 and 6.11 PySide type systems omit Labs Style Kit's C++ bindings.
[Release pins](../generator/qt_targets.json)

## Bundled runtime and replacement

At first use, the loader extracts the runtime files the app uses into a private
cache. It creates `bend-qt/` under the first absolute directory in
`BEND_QT_CACHE_DIR` or `XDG_CACHE_HOME`, in that order. The fallback is
`~/.cache/bend-qt` on Linux and `~/Library/Caches/bend-qt` on macOS.
The loader verifies content when writing and repairs changed entries.
Cleanup skips entries that a running program holds. It can remove an unused entry after a week.

Set `BEND_QT_RUNTIME` to an absolute installation prefix to use a complete replacement with
the same Qt version and native ABI. The loader sets the plugin, QML and WebEngine paths from
that prefix and checks for conflicting Qt or ICU libraries already loaded in the process.
System Qt upgrades do not replace the bundled runtime.
[Qt's LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations)

## Component notices

The archive includes `notices/` next to `qt.bend`. Start with `BUILDING.txt`
and `corresponding-sources.json` for rebuild instructions and source hashes.
The directory also contains component notices and the original Qt bills of materials.

BendHub embeds these files in the runtime. After a bundled launch, look under
`bend-qt/<hash>/notices/` in the [runtime cache](#bundled-runtime-and-replacement).
An app can use several cache entries. To inspect every component before running
an app, download the matching package archive.

## Release inputs

The `prepare` step writes the runtime manifest. Pass that file to the generator with
`--runtime-manifest FILE`. The manifest identifies each file’s source and license. It also lists the
package license, component notices, matching source archives, submodules and build information.
Qt's installer SPDX files supply binary licenses and checksums. For a file missing from
that inventory, record its checksum, source and license separately. If you leave data
out of the bundle, record why.
[Build commands](../generator/README.md) ·
[Manifest validation](../generator/runtime_release.py)

On macOS, each package ships only its CPU's slice of the Qt frameworks, plugins
and helpers. The packager verifies these against the original Qt installer,
omits the SDK headers and re-signs the containing frameworks. The WebEngine
helper retains its Qt signature and entitlements.

Source preparation checks the upstream revision and source inventory, including Git
submodules and overlays. The release pins document the Qt 6.11.3 Remote Objects `.tag`
discrepancy and both expected hashes. The asset audit uses REUSE to resolve license
expressions from the checked sources. Before distributing the package, check that the source archives
include the required submodules. Also check the build instructions and third-party notices.
[Source preparation](../generator/qt_sources.py) ·
[Asset audit](../scripts/audit-qt-runtime-assets.py)

## Release checks

For the commit you plan to release, check the results for first and repeat launches,
replacement runtimes, conflicting libraries, module retention and builds from a fresh Hub import. [CI checks and artifacts](maintainer-workflow.md#continuous-integration)
