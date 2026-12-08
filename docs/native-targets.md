# Qt 6.12.0 native packages

Choose the package for the operating system and CPU where the Bend executable
will run. Each package has its own Hub content ID and contains the complete
binding profile compiled for that target.

| Target | GitHub runner | Generated directory | Qt at runtime |
| --- | --- | --- | --- |
| Linux x86-64 | `ubuntu-24.04` | `qt612` | Bundled, with an installed-runtime override |
| Linux ARM64 | `ubuntu-24.04-arm` | `qt612-linux-arm64` | Installed Qt 6.12.0 |
| macOS Intel | `macos-26-intel` | `qt612-macos-x86_64` | Installed Qt 6.12.0 frameworks |
| macOS Apple Silicon | `macos-26` | `qt612-macos-arm64` | Installed Qt 6.12.0 frameworks |

Import the matching package and build with `bend main.bend -o app` using Bend
2.0.40. On macOS, set `BEND_QT_RUNTIME` to the Qt prefix containing `lib`,
`plugins` and `qml` if Qt is outside the framework search path. On Linux ARM64,
put the kit’s `lib` directory on `LD_LIBRARY_PATH` when using a private Qt installation.
On macOS the default native binding cache is `~/Library/Caches/bend-qt`.
An absolute `BEND_QT_CACHE_DIR` overrides the cache location.

## What CI checks

Every push to main and every pull request builds all four packages. Each
native runner builds a consumer from a temporary Hub registry, then runs it.
The consumer connects a Qt signal to a Bend handler and lets QML construct
a Bend-defined object and write its property. The test checks the executable
architecture and observes the callbacks at runtime. [Consumer source](../scripts/fixtures/target-callbacks.bend)

Linux x86-64 additionally runs the bundled-runtime, determinism and release
checks. For each installed-Qt target the workflow checks the full profile and
the generated file hashes before archiving the package with its generation
and consumer receipts. The artifacts are available on the workflow run for
seven days. [Build workflow](../.github/workflows/qt-builds.yml)
