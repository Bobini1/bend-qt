# Qt 6.10.3 bindings for native Bend

`qt@6.10.3.1` targets Bend 2.0.40 on Linux x86-64. It bundles matching Qt libraries, plugins
and QML assets. The host supplies system libraries and graphics drivers.

Save this as `main.bend` next to `qt.bend`. If you fetched the package through
BendHub, replace `./qt.bend` with its Hub import path.

```bend
import Base
import ./qt.bend as Qt

def example() -> Qt.Action(Unit):
  Qt.QObject.with(Unit, Qt.QObject.new(),
    object => Qt.QObject.setObjectName(object, "Bend"))

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, example()))
```

This example creates a QObject, names it and exits without opening a window.

```sh
bend main.bend -o app
./app
```

Qt calls return `Action(A)`. Here, `QObject.with` releases the object whether
`setObjectName` succeeds or returns an error. Create a `QApplication` before using widgets.

A Core-only program omits optional GPL groups. If an import appears only in QML, load
its group explicitly, for example with `Modules.Graphs.load()`.

On the first Qt call, the loader caches the runtime and native bindings under
`$XDG_CACHE_HOME/bend-qt`, or `~/.cache/bend-qt` by default. Set
`BEND_QT_CACHE_DIR` to an absolute directory to put the `bend-qt` cache there.
To use your own Qt build, set `BEND_QT_RUNTIME` to its absolute installation
prefix. It must provide the same Qt version and native ABI.

The release artifact's `coverage.json` records generated and unsupported signatures. The
original generator and Bend glue use MIT. See the accompanying `LICENSE`, component notices
and corresponding-source information for Qt and third-party terms.
