# Qt 6.12.0 for Bend

Build native Bend applications with Qt Widgets, Qt Quick, and QML. This package
bundles Qt 6.12.0 for Linux x86-64 and targets Bend 2.0.40.

## Example

This timer prints `Timer fired` and exits. Save it as `main.bend` next to the
package's `qt.bend`. With a BendHub package, use its `0x<hash>/qt.bend`
import path instead.

```bend
import Base
import ./qt.bend as Qt

def on_timeout(message: String) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    Qt.Action.lift(Unit, IO.print(message))
    Qt.QCoreApplication.exit__Int32(Qt.Int32{0})

def timer() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QCoreApplication <- Qt.QCoreApplication.new()
    +clock: Qt.QTimer <- Qt.QTimer.new()
    connection: Qt.Connection <- Qt.Signal.connect(
      ~Qt.QTimer.timeout(), ~String, ~on_timeout, clock, "Timer fired")
    Qt.QTimer.start__Int32(clock, Qt.Int32{10})
    code: Qt.Int32 <- Qt.QCoreApplication.exec()
    return Unit{}

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, timer()))
```

Build and run with Bend 2.0.40 on Linux x86-64. `qt@6.12.0.1` bundles Qt
6.12.0. The timer runs in a terminal.

```sh
bend main.bend -o app
./app
```

**Disk cache.** On the first Qt call, the program writes the bundled libraries
and assets it uses to `$XDG_CACHE_HOME/bend-qt`. If `XDG_CACHE_HOME` is unset
or relative, it uses `~/.cache/bend-qt`. Set `BEND_QT_CACHE_DIR` to an absolute
directory to put the `bend-qt` cache there. Later runs reuse the cached files.
To use your own matching Qt installation, set `BEND_QT_RUNTIME` to its absolute
prefix. [Runtime selection and distribution terms](https://github.com/Bobini1/bend-qt/blob/main/docs/distributions.md)

`Qt.run` keeps the timer and its connection alive while `exec` runs. When the
action returns, it disconnects the handler and releases the objects.
[Actions and ownership](https://github.com/Bobini1/bend-qt/blob/main/docs/embedding.md#actions-and-ownership)

- [Qt values and conversions](https://github.com/Bobini1/bend-qt/blob/main/docs/coverage.md#values-and-conversions)
- [Find a method in the coverage report](https://github.com/Bobini1/bend-qt/blob/main/docs/coverage.md#read-the-report)
- [Define a QML type in Bend](https://github.com/Bobini1/bend-qt/blob/main/docs/bend-qml-types.md)
- [Application examples](https://github.com/Bobini1/bend-qt/blob/main/docs/coverage.md#application-examples)
- [Packages for Linux ARM64 and macOS](https://github.com/Bobini1/bend-qt/blob/main/docs/distributions.md#native-targets)

The generator and Bend glue use MIT. See the package's `LICENSE` and component
notices for the terms covering the bundled Qt and third-party files.
