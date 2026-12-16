# Bend Qt

Build native Qt Widgets and Qt Quick applications with Bend 2.0.40.

Open a successful [Qt build on master](https://github.com/Bobini1/bend-qt/actions/workflows/qt-builds.yml?query=branch%3Amaster).
Under **Artifacts**, choose the name starting with `bend-qt-` for your Qt version,
OS and CPU. Linux x86-64 omits the platform, as in `bend-qt-6.12.0-1`. Each
package includes its Qt runtime. [Supported targets](docs/distributions.md#native-targets)

Unpack the archive inside the download and save the example from its README
as `main.bend` next to `qt.bend`. From that directory, compile and run it.
[Timer example](packages/README.md#example)

```sh
bend main.bend -o app
./app
```

## Application examples

Start with the [timer, button, or QML greeting](examples/qt612) for a single-file Bend example.

- **Widget Gallery** builds the controls, lays them out, and connects their signals in Bend. [Window and handlers](examples/gallery/main.bend) · [Widget panels](examples/gallery/controls.bend)
- **File System Explorer** browses local files and displays their contents in a Qt Quick editor. [Application and model](examples/filesystemexplorer/main.bend) · [Bend backend](examples/filesystemexplorer/backend.bend)
- **Wearable** launches a watch interface with clocks, alarms, weather, and navigation. [Bend entry point](examples/wearable/main.bend) · [QML screens](examples/wearable/Wearable)

To run a port from this checkout, unpack Qt 6.12.0 for your platform into
`packages/qt612/` so it contains `qt.bend`. Run the commands above from the
port’s directory. Explorer and Wearable load QML and artwork beside the
executable. Explorer opens your home directory by default, or accepts a path
such as `./app .`.

To find a Qt method’s Bend name or see why the generator skipped it, use the [coverage guide](docs/coverage.md).

To build the bindings themselves, follow the [generator instructions](generator/README.md).
The generator and Bend glue use MIT. Qt and its third-party components keep their
own licenses. [License](LICENSE) · [Distribution terms](docs/distributions.md)
