# Qt package distributions

## Native targets

Choose the package for the OS and CPU where the executable will run. Each Qt 6.12.0
package has its own Hub content ID and contains the full binding profile for its target.

| Target | CI runner | Generated directory | Qt at runtime |
| --- | --- | --- | --- |
| Linux x86-64 | `ubuntu-24.04` | `qt612` | Bundled Qt 6.12.0 |
| Linux ARM64 | `ubuntu-24.04-arm` | `qt612-linux-arm64` | Installed Qt 6.12.0 |
| macOS Intel | `macos-26-intel` | `qt612-macos-x86_64` | Installed Qt 6.12.0 frameworks |
| macOS Apple Silicon | `macos-26` | `qt612-macos-arm64` | Installed Qt 6.12.0 frameworks |

Build with Bend 2.0.40 and `bend main.bend -o app`. Older packages bundle Qt
on Linux x86-64. [Qt 6.10.3](../packages/qt610/README.md) · [Qt 6.11.3](../packages/qt611/README.md)

On Linux ARM64, add the Qt kit's `lib` directory to `LD_LIBRARY_PATH` if you
installed Qt outside the system search path. On macOS, set `BEND_QT_RUNTIME`
to the kit directory containing `lib`, `plugins` and `qml` if the loader can't
find the frameworks. The macOS loader caches bindings in `~/Library/Caches/bend-qt`.
An absolute `BEND_QT_CACHE_DIR` takes precedence over `XDG_CACHE_HOME` on macOS.
Both select the parent of the `bend-qt` cache directory.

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

At first use, the Linux x86-64 loader extracts the retained runtime and native bindings into
a private cache under `$XDG_CACHE_HOME/bend-qt`, defaulting to `~/.cache/bend-qt`. It
verifies content when writing, reuses files whose stamps match and repairs changed entries.
Cleanup skips entries that a running program holds. It can remove an unused entry after a week.

Set `BEND_QT_RUNTIME` to an absolute installation prefix to use a complete replacement with
the same Qt version and native ABI. The loader sets the plugin, QML and WebEngine paths from
that prefix and checks for conflicting Qt or ICU libraries already loaded in the process.
System Qt upgrades do not replace the bundled runtime.
[Qt's LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations)

## Release inputs

The `prepare` step writes the runtime manifest. Pass that file to the generator with
`--runtime-manifest FILE`. The manifest identifies each file’s source and license. It also lists the
package license, component notices, matching source archives, submodules and build information.
Qt's installer SPDX files supply binary licenses and checksums. For a file missing from
that inventory, record its checksum, source and license separately. If you leave data
out of the bundle, record why.
[Build commands](../generator/README.md) ·
[Manifest validation](../generator/runtime_release.py)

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
