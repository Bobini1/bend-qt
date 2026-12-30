# Qt for Bend

Build native applications with Qt Widgets, Qt Quick, and QML using Bend 2.0.40.
Choose the package for your Qt version, operating system, and CPU. Each package
includes its matching Qt runtime. [Supported targets](https://github.com/Bobini1/bend-qt/blob/master/docs/distributions.md#native-targets)

## Example

This timer prints `Time is up.` and exits. Save it as `main.bend` next to the
package's `qt.bend`. With a BendHub package, use its `0x<hash>/qt.bend`
import path instead.

```bend
import Base
import ./qt.bend as Qt

def finished(message: String) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    Qt.Action.lift(Unit, IO.print(message))
    Qt.QCoreApplication.quit()

def demo() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QCoreApplication <- Qt.QCoreApplication.new()
    Qt.QTimer.singleShotWithHandler(~String, ~finished, Qt.Int32{250}, "Time is up.")
    code: Qt.Int32 <- Qt.QCoreApplication.exec()
    return Unit{}

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, demo()))
```

Build and run the timer in a terminal. On Linux x86-64, compiling this example
with Bend 2.0.40 used about 8 GiB of RAM.

```sh
bend main.bend -o app
./app
```

**Disk cache.** On the first Qt call, the app extracts the libraries and assets it
uses. The default cache is `~/.cache/bend-qt` on Linux and
`~/Library/Caches/bend-qt` on macOS. To choose another location, set
`BEND_QT_CACHE_DIR` or `XDG_CACHE_HOME` to an absolute directory. The loader
uses the first absolute path in that order and creates `bend-qt` inside it.
To use your own matching Qt installation, set `BEND_QT_RUNTIME` to its absolute
prefix. [Runtime selection and distribution terms](https://github.com/Bobini1/bend-qt/blob/master/docs/distributions.md)

The runtime owns the application object. Call `Qt.QCoreApplication.quit()` to end the event loop.
[Actions and ownership](https://github.com/Bobini1/bend-qt/blob/master/docs/embedding.md#actions-and-ownership)

- [Qt values and conversions](https://github.com/Bobini1/bend-qt/blob/master/docs/coverage.md#values-and-conversions)
- [Find a Qt method or callback in Bend](https://github.com/Bobini1/bend-qt/blob/master/docs/coverage.md#read-the-report)
- [Define a QML type in Bend](https://github.com/Bobini1/bend-qt/blob/master/docs/bend-qml-types.md)
- [Gallery, File System Explorer, and Wearable source](https://github.com/Bobini1/bend-qt/tree/master/examples)

The generator and Bend glue use MIT. See the package's `LICENSE` and component
notices for the terms covering the bundled Qt and third-party files. Downloaded
archives include a `notices/` directory. For Hub imports, see
[where to find the embedded notices](https://github.com/Bobini1/bend-qt/blob/master/docs/distributions.md#component-notices).
