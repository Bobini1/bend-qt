# Bend Qt

Qt bindings for Bend 2.0.40. In the button and timer example, Bend clicks a button
and Qt calls a Bend handler before the click returns. [Example](examples/qt612/main.bend)

Open a successful [Qt build on main](https://github.com/Bobini1/bend-qt/actions/workflows/qt-builds.yml?query=branch%3Amain).
Under **Artifacts**, choose the name starting with `bend-qt-` for your Qt version,
OS and CPU. Linux x86-64 omits the platform, as in `bend-qt-6.12.0-1`. Each
package includes its Qt runtime. [Supported targets](docs/distributions.md#native-targets)

Unpack the archive inside the download and save the example from its README
as `main.bend` next to `qt.bend`. From that directory, compile and run it.
[Qt 6.12 timer example](packages/qt612/README.md)

```sh
bend main.bend -o app
./app
```

To find a Qt method’s Bend name or see why the generator skipped it, use the [coverage guide](docs/coverage.md).

To build the bindings themselves, follow the [generator instructions](generator/README.md).
The generator and Bend glue use MIT. Qt and its third-party components keep their
own licenses. [License](LICENSE) · [Distribution terms](docs/distributions.md)
