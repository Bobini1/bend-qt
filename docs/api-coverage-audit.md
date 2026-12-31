# Qt 6.12 API coverage audit

The files below record how Bend handles APIs from PySide6 6.12.0 on Linux
x86-64. They answer questions that a list of generated names leaves open,
such as whether a returned pointer keeps its owner alive. To look up what
your build generated, use its `coverage.json`. [Coverage guide](coverage.md)

| Look up | What the file records |
| --- | --- |
| [Python-added signatures](api-coverage-signatures.json) | Which classes expose the overload, how to write the call in Bend, or why Bend omits it. |
| [PySide helper classes](pyside-helper-class-audit.json) | Nested aliases, concrete template specializations and Python-specific classes missing from Shiboken's native class model. |
| [Native pointer and reference returns](native-pointer-return-audit.json) | Who owns the result, when a view expires and where Bend offers an owning copy. |
| [Callbacks](callback-coverage-audit.json) | Which class declares the callback, whether Qt can dispatch it to Bend and why the generator excludes it. Each entry cites its evidence. |

## Python additions

PySide adds overloads in its binding code. For a child search, Bend takes the
type from the class in `T.findIn` or `T.findAllIn`. To connect a callable,
use a typed `Signal`. To register a QML type, define its schema and call the
registration function. Python object identity, pickle protocols and NumPy
memory layout are specific to Python. For a native buffer, check whether the
Bend overload copies the data or returns a view that expires with its owner.
[Signature details](api-coverage-signatures.json)

## Native metadata and process setup

**Empty metadata.** PySide accepts `QMetaObject()`, which has none of the
metadata tables that `className()` and `propertyCount()` read. The pinned PySide tests called each method in a separate process.
Both processes exited with SIGSEGV. In Bend, get a populated metaobject from `QObject.metaObject`
or `QMetaType.metaObject`. [Qt metadata layout](https://github.com/qt/qtbase/blob/v6.12.0/src/corelib/kernel/qobjectdefs.h) · [Generator classification](../generator/coverage_inventory.py)

**Child process modifiers.** Qt allows `QProcess.failChildProcessModifier`
only inside a child modifier, between fork and exec. PySide exposes that
function and omits the corresponding `setChildProcessModifier` callback.
Running Bend in the child could try to acquire a lock that another thread
held at fork. Bend excludes both calls. Use Qt's `UnixProcessParameters`
for declarative child setup. [Qt process source](https://github.com/qt/qtbase/blob/v6.12.0/src/corelib/io/qprocess.cpp) · [Qt's modifier contract](https://doc.qt.io/qt-6/qprocess.html#failChildProcessModifier)

## Native signatures and lifetimes

| Case | What you can rely on |
| --- | --- |
| Protected members | PySide exposes some protected constructors, virtuals, fields and bitfields on Qt objects. A borrowed field such as `QPaintEngine.Fields.state` can point somewhere else even while its owner lives. Bend checks what the field points to before using the view. [Protected API](protected-api.md) |
| Qt properties | Reading a value through Qt's property system requires a copy constructor. For a native bindable, the value must also support copy assignment. In pinned PySide, string and byte views either lacked a valid property metatype or failed on a reflected read. [Property matrix](property-system.md) |
| Raw storage and model indexes | `QGlyphRun.setRawDataSnapshot` copies the glyph indexes and positions into storage the run owns. PySide's `QAbstractProxyModel.createSourceIndex` takes an explicit native pointer for opaque storage. Bend's `ModelData` checks the origin of that storage. [Pointer-return audit](native-pointer-return-audit.json) |
| Private signal arguments | Qt emitted `QQuickWindow.closing` and the two `QAreaSeries` gradient-change signals in the PySide tests. PySide could not convert their private pointer arguments for a Python handler. To observe the notification alone, connect the native signal to a method with no arguments. |
| Script singletons | A Bend factory registered with `Qml.registerScriptSingleton` returns a `QJSValue`. If it returns a managed value, that value must come from the engine that requested it. [Two-engine QML test](../scripts/fixtures/qml-script-singletons.bend) |
| Platform handles | Bend checks the handles returned by the X11 and Wayland application interfaces. If you extract an `unsafeAddress`, you must still use it on the correct thread and within the native object's lifetime. [PySide conversion](https://github.com/pyside/pyside-setup/blob/v6.12.0/sources/pyside6/PySide6/glue/qtgui.cpp) |
| Resource registration | Use `QResource.registerResource_1_QByteArray` for RCC data or `QResource.registerResource_1_String` for a filename. The matching `unregisterResource_1_QByteArray` and `unregisterResource_1_String` calls take the same arguments. The resource compiler emits private tables for the raw `qRegisterResourceData` functions. [Qt resource header](https://github.com/qt/qtbase/blob/v6.12.0/src/corelib/io/qresource.h) · [RCC emitter](https://github.com/qt/qtbase/blob/v6.12.0/src/tools/rcc/rcc.cpp) |

## Callback coverage boundary

Qt marks `QPaintDevice.sharedPainter` as internal. Bend excludes both calls
to that method and overrides of it. Other exclusions include the reserved
accessibility hook, QBasicReadWriteLock's tagged-state helpers and raw
native-interface resolvers. The generator records the reason for each and
names a public alternative where one exists. [Qt paint-device source](https://github.com/qt/qtbase/blob/v6.12.0/src/gui/painting/qpaintdevice.cpp#L65-L71) · [Source classifications](../generator/coverage_inventory.py)

To query resources used by Qt Quick, call `QQuickWindow.rendererInterface`.
Qt Quick owns the renderer and has no public API for installing a replacement
`QSGRendererInterface`. It can use Vulkan internally. The direct Vulkan
device, memory and command APIs live on the experimental
`archive/vulkan-expansion` branch. [Callback audit](callback-coverage-audit.json)

## Auditing a candidate

Find the declaring class and exact C++ signature in the generated report.
Read the Qt declaration and the pinned PySide type system to see who owns
the result, which thread may use it and whether PySide removed or added an
overload. If a borrowed object's lifetime is unclear, for example, try
replacing or destroying its owner in PySide. Add a Bend consumer that makes
the same calls, regenerate the package and run the test.
[Read the report](coverage.md#read-the-report) · [Verify the build](maintainer-workflow.md#verify-an-existing-build)
