# Maintainer build workflow

On Ubuntu 24.04 x86-64, install the pinned Qt kit and extractor, then run the commands
below from the repository root.
[Generator setup](../generator/README.md)

## Test a binding change

```sh
python3 scripts/maintain-qt612.py prepare
python3 scripts/maintain-qt612.py focus --only properties
python3 scripts/maintain-qt612.py focus --only transition-constructors --module QtStateMachine
```

`prepare` extracts reusable API metadata. Run it again after changing extraction code,
profiles, headers or pinned upstream sources. If you only changed a runtime template or emitter,
go straight to `focus`. Repeat `--only` and `--module` to select fixtures. Add `--rhi`
for the version-bound RHI checks.

## Build and test the full package

Prepare the bundled runtime manifest, then run full generation and the canonical check.

```sh
python3 scripts/ci-qt-build.py --qt-version 6.12.0 prepare
python3 scripts/maintain-qt612.py final --runtime-manifest build/runtime-release-6.12.0/runtime-release.json
```

If generation would remove a public name, the build stops before compiling C++.
For an intentional removal, put the owner and public name in a JSON file and pass it
with `--reviewed-removals FILE`.

```json
{"reviewed": [["NativeOwner", "PublicOwner.removedMethod"]]}
```

Add `--charts` for the Charts and DataVisualization fixtures or `--setup-examples` for the
setup examples. The canonical checker supports `--part NAME` and `--combine` for runs split
across machines. [Release inputs](distributions.md#release-inputs)

## Resume an interrupted build

Run the same `final` command again. It reuses completed stages if the package, sources,
toolchain and native dependencies still match their recorded hashes. To rerun the tests
on an existing build, place `--force-stage canonical` before `final`. Use
`--force` to rerun all selected stages.

`--jobs` also sets the default number of native compiler workers unless you set
`BQT_SHARD_JOBS`. Each concurrent native job can start several compilers. If the build runs out of memory,
lower `BQT_SHARD_JOBS` for compilation or `BQT_STATE_JOBS` for analysis. The native
build reports give compiler timings and peak memory use. [Compiler settings](../generator/native_shards.py) ·
[Analysis settings](../generator/shared_state.py)

For builds on a WSL-mounted Windows drive, `native-workspace.json` shows where the compiler put its
intermediate files. `BQT_NATIVE_WORKSPACE` accepts an absolute directory or `off`.
[Native workspace implementation](../generator/native_workspace.py)

## Find the logs

Look for the stage logs and receipts under `build/qt612-maintain/stages/`. The final `receipt.json`
records which checks you requested and whether they all passed. Use `--state-dir`
or `--source-work` before the subcommand to change the workflow-state or extraction
directory. If you change how the script runs or resumes stages, run
`python3 scripts/check-qt-maintenance-workflow.py`.

## Continuous integration

Every push to `master` and every pull request runs two workflows. **Checks** runs the
setup examples, proofs and CI configuration tests. **Qt builds** compiles the packages
and tests imports through a temporary BendHub registry. Both support manual runs.
[Checks workflow](../.github/workflows/checks.yml) · [Qt builds workflow](../.github/workflows/qt-builds.yml)

| Package | What CI verifies |
| --- | --- |
| Qt 6.12.0, Linux x86-64 | Seven jobs test the bundled package. An independent build must produce the same digest. The final job checks each test receipt against the package, test sources and options. |
| Qt 6.12.0, Linux ARM64 and both Macs | Each [native build](../.github/workflows/qt-native.yml) imports the complete package into an empty Hub cache, compiles a consumer and checks its CPU architecture. Once that build succeeds, a fresh runner with the target CPU runs the Widgets, signal and QML checks. The Intel build uses x86-64 tools under Rosetta and the consumer runs on Intel hardware. |
| Qt 6.10.3 and 6.11.3, Linux x86-64 | Each job builds and runs Core, mixed-module and QML programs and checks callbacks, models and protected getters against its Qt version. |

Every package check rejects unreviewed name removals and native binding gaps.
Commit the regenerated name lock with any API change. CI fails if Linux generation
changes the checked-in lock or another target diverges from its reviewed baseline.
The Linux x86-64 extension job also builds and launches the button, QML greeting,
Gallery, File System Explorer and Wearable under Xvfb. The distribution check runs
the timer from the README. To rerun the window checks locally, use
`python3 scripts/check-qt-examples.py` with the generated Linux package.

The publication check sends the package to a temporary local registry. It records
the request size in `build/qt612/check/publication/receipt.json`. Only the public
Hub can confirm that it accepts a request of that size.

Open the run for your commit to download the package or inspect a failed job's logs.
Package artifacts are available for seven days.
[Qt build runs](https://github.com/Bobini1/bend-qt/actions/workflows/qt-builds.yml) ·
[Signal and QML test program](../scripts/fixtures/target-callbacks.bend)
