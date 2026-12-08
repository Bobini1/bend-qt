# Bend Qt

Qt bindings for Bend 2.0.40. In the button and timer example, Bend clicks a button
and Qt calls a Bend handler before the click returns. [Example](examples/qt612/main.bend)

Choose a package for the Qt version, OS and CPU where your program will run. Linux
x86-64 packages include Qt. The Qt 6.12.0 packages for Linux ARM64, Intel Mac and
Apple Silicon use an installed copy of Qt. You can download packages from CI.
Publishing them to BendHub takes a separate step. [Native packages](docs/distributions.md#native-targets)
· [Build artifacts](docs/maintainer-workflow.md#continuous-integration)

Once your program imports the package, compile and run it with Bend.

```sh
bend main.bend -o app
./app
```

Start with the [timer example](packages/qt612/README.md). To find a Qt method’s
Bend name or see why the generator skipped it, use the [coverage guide](docs/coverage.md).

To build the bindings themselves, follow the [generator instructions](generator/README.md).
The generator and Bend glue use MIT. Qt and its third-party components keep their
own licenses. [License](LICENSE) · [Distribution terms](docs/distributions.md)
