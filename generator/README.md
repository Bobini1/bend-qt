# Qt binding generator

The generator builds BendHub packages for Bend 2.0.40. It runs the unmodified
Shiboken ApiExtractor on matching Qt headers and PySide type systems, then emits
Bend declarations, native Qt wrappers and the C effects that load them. Each
package targets one Qt release, operating system and CPU. For application code,
start with the [package README](../packages/README.md).

## Build and verify Qt 6.12.0

Run these commands from the repository root on Ubuntu 24.04 x86-64. The build
uses Python 3.12, CMake 3.25 or newer, Ninja, Git, Clang and LLVM 19, and GCC
13's C++ headers and libraries. Verification also uses Bend 2.0.40 and Lean
4.34.0. CI uses the same [Ubuntu dependencies](../scripts/ci-apt-install.sh)
and [Bend and Lean setup](../scripts/install-ci-tools.sh).

```bash
bash scripts/setup-qt-generator.sh --qt-version 6.12.0
python3 scripts/ci-qt-build.py --qt-version 6.12.0 prepare
python3 scripts/ci-qt-build.py --qt-version 6.12.0 generate
xvfb-run -a -s '-screen 0 1280x1024x24' python3 scripts/ci-qt-build.py --qt-version 6.12.0 verify
```

Look in `packages/qt612/` for the generated package and `build/qt612/` for the
extracted API, logs and generation receipt. The setup script keeps the Qt kit and
pinned extractor under `~/.cache/bend-qt-generator`. Before compilation, `prepare`
checks the corresponding source and license notices for the bundled runtime.
The [target matrix](../docs/distributions.md#native-targets) lists the build and
test runners for Linux ARM64 and macOS. [Release inputs](../docs/distributions.md#release-inputs)

While editing property bindings, you can run just the property test. Prepare the
extraction once, then repeat the second command as you edit.

```bash
python3 scripts/maintain-qt612.py prepare
python3 scripts/maintain-qt612.py focus --only properties
```

For extraction and emission options, run `python3 generator/generate.py --help`.
The [maintainer workflow](../docs/maintainer-workflow.md) covers fixture selection,
parallel compilation, resuming interrupted builds and running the final checks.

## Change a binding

To add a module, list it in the profile and install its development headers. The
generator reads the classes and methods from the matching PySide type systems.
[Module profile](qt612/profile.json) · [Discovery code](upstream.py) · [Version pins](qt_targets.json)

For argument conversions and ownership, check the Shiboken metadata and the Qt
declaration. A value handle owns its C++ copy. If the copied value points to another
object, Qt's lifetime rules still apply to that object. The generator records skipped
signatures and the reasons in `coverage.json`. [Binding adapters](adapters.py) ·
[Coverage audit](../docs/api-coverage-audit.md)

Run `python3 generator/generate.py --nullability-only` to see which PySide
annotations, Qt defaults and adapter rules determine each pointer type in
`build/qt612/pointer-nullability.json`.

For widget setters, [the reset inventory](qt_widget_nulls.py) records where Qt
documents passing `nullptr` to clear a property. To refresh it, run
`python3 scripts/update-qt-widget-nulls.py SOURCES` with the directory containing
the pinned `qtbase-<revision>.tar.gz` archives for all supported releases.

Adding an overload must preserve the names callers already use. Full generation
writes the name lock. Review every removal before passing `--acknowledge-removed-names`.
Each Qt version has a shared lock. For 6.12, both Macs also use the
[macOS differences](qt612/macos.names.json) for APIs Qt adds or omits there.
CI compares the generated Bend names and signatures against that baseline.
[Naming rules](overload_names.py) · [Qt 6.12 name lock](qt612/names.lock.json)

Qt and Bend share the main thread. A Qt call can run a Bend signal handler or virtual
override before it returns. Public calls return `Action(A)`. A `Type.with` scope
releases its handle even when the body returns an error. [Runtime model](../docs/embedding.md)
· [Action implementation](templates/action.bend)

## Tests

For the tests required on each target, see the [maintainer workflow](../docs/maintainer-workflow.md#continuous-integration).

When you change Action or its laws, run the proof checker with its negative controls.
The proofs cover how Action composes continuations and which error it returns when
both the body and cleanup fail. Native effects, scheduling and destruction rely on
integration tests. [Proof boundary](../docs/action-proofs.md)

```bash
python3 scripts/check-qt-action-proofs.py --mutation-checks
```
