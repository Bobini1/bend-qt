# Qt examples for Bend

These programs use Bend 2.0.40 and the generated Qt 6.12 package on Linux
x86-64. If your checkout has no `packages/qt612/qt.bend`, download the Qt
6.12.0 package artifact from a [successful Qt build](https://github.com/Bobini1/bend-qt/actions/workflows/qt-builds.yml)
for your revision. Unzip the artifact and extract its
`bend-qt-6.12.0.tar.zst` archive into the checkout root.

From `examples/qt612`, build and run the timer:

```sh
bend timer.bend -o timer
./timer
```

| Program | What to try |
| --- | --- |
| [Timer](timer.bend) | Run it in a terminal. A one-shot timer prints “Time is up.” and ends the event loop. |
| [Button](button.bend) | Build `button.bend` the same way and run it on a desktop. Click the button to quit through a Bend signal handler. |
| [QML greeting](greeting.bend) | Build `greeting.bend` and run it from this directory so it can load [Main.qml](Main.qml). The window displays the message from a Bend singleton. Close the window to quit. |

Each program opens one `Qt.run` scope. Its objects and signal connections
stay alive through the event loop and are released when the scope ends.

See the [package guide](../../packages/qt612/README.md) for more APIs and the
[integration fixtures](../../scripts/qt612-fixtures) for checks of specific Qt behavior.
