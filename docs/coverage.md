# Finding a Qt binding

Search `qt.bend` for the C++ name. The `# C++:` comment above a method
shows its native signature and any defaults the binding supplies.
`Qt.Internal` and `raw_*` are private to the generator.

## Overload names

When one overload takes fewer arguments than the rest, it gets the bare name
if available. A suffix counts the arguments you pass, including the receiver.
For example, `QWidget.resize_3(widget, width, height)` takes three arguments.
Constructors have no receiver. Types break ties, as in `QTimer.start_2_Int32`.
Adding overloads preserves existing names.

## Read the report

The [build archive](https://github.com/Bobini1/bend-qt/actions/workflows/qt-builds.yml?query=branch%3Amaster)
for your [Qt version and target](distributions.md#native-targets) includes
`coverage.json` beside `qt.bend`. BendHub imports omit the report.

To find the Bend names for `QProcess` overloads and see which signatures
the generator skipped, run these queries from the package directory.

```sh
jq -r '.generated[] | select(.class == "QProcess") | [.signature, .bend_name] | @tsv' coverage.json
jq '.native_coverage.unique_exclusions[] | select(.owner == "QProcess")' coverage.json
```

To find [callbacks](embedding.md#handlers), search both virtual overrides
(`QAbstractItemModel.Virtual.data.handle`) and methods that accept a handler
(`QTimer.singleShotWithHandler`).

```sh
jq -r '.callbacks | (.virtual_methods[], .function_callbacks[]) | [.signature, .bend_name] | @tsv' coverage.json
```

| Field | What to look for |
| --- | --- |
| `qt_modules`, `classes`, `native_modules[].coverage` | Included modules and classes. Charts and DataVisualization have a separate report because some names overlap with Graphs. |
| `generated`, `merged_overloads` | Names, types, defaults and C++ overloads that share a Bend binding. |
| `excluded_classes`, `excluded`, `native_coverage.unique_exclusions` | Reasons for omissions. The last field groups inherited copies and lists alternatives where available. |
| `extraction_omissions` | Declarations Shiboken rejected before generation. |
| `native_signals`, `callbacks` | Signal arguments, virtual overrides, stored functions and callback exclusions. |

For a missing method, search by its declaring class and exact C++ signature.
Some C++ templates have a Bend equivalent, such as [typed child lookup](qt-convenience-apis.md#child-lookup).
The [API coverage audit](api-coverage-audit.md) explains differences from PySide.

## Values and conversions

- **Nullable handles.** Pass `Some{object}` or `None{}` for `Maybe<&2, T>`.
  `Action.requireSome(T, action)` unwraps a result or fails with `ENODATA`
  if it's missing. [Pointer examples](../scripts/fixtures/pointer-nullability.bend)
- **Numbers.** Write `Int32{42}` or `Int32.neg(7)`. `Int32.word` returns the
  two's-complement bits. Narrow integer inputs have range checks. `Int64`,
  `UInt64`, `QCborTag` and `F64` store the low word first. `F64` preserves
  double precision for `qreal`. Its arithmetic returns Actions. A C++ `float`
  parameter narrows on the native call. [Numbers](../tests/qt612/numbers.bend)
- **Flags.** Use the enum type `E` for `QFlags<E>`. Start with `E{0}`, combine
  with `.|.`, intersect with `.&.`, toggle with `.^.` and clear bits with
  `E.without`. `E.has` implements Qt's `testFlag`.
  [Flag examples](../tests/qt612/public-fields.bend)
- **Strings and bytes.** Strings and string views copy through UTF-8.
  `QByteArray.fromBytes` accepts a `List<&2, U32>` of bytes from 0 to 255,
  including zeros. `toBytes` recovers them. A `QByteArrayView` input borrows
  a `QByteArray` for the call. A returned view becomes an owning copy.
- **Containers.** Lists, vectors, string lists and sets use Bend lists.
  Maps and hashes use lists of `PairValue<K, V>`. Sets drop duplicates,
  unique maps keep the last value for each key and multimaps keep all values.
  `QMap` sorts keys. Hashes and sets have no guaranteed order.
  `std::optional<T>` uses `Maybe`. [Container examples](../tests/qt612/containers.bend)
- **Output parameters.** A single output returns directly. Multiple outputs
  use a record such as `QJsonDocument.fromJson.Result`. Its `result` field
  holds the native return value for a non-void call. Qt's in-place changes
  persist even if output conversion fails. [Output records](../tests/qt612/outputs-extended.bend)

## Ownership and storage

Use `.with` on a returned record or container such as `List_QUrl` to release
the copies it owns. This leaves borrowed objects alone. A copied model
index still needs its model. A text edit can invalidate a copied iterator.
[Actions and ownership](embedding.md#actions-and-ownership)

A QObject upcast or checked `Derived.cast(object)` refers to the same object.
Upcasting a value to a copyable base returns an Action that creates an owning
copy. A const getter can give a read-only handle. Mutation fails with `EPERM`
until a mutable getter gives a writable alias. A pure upcast preserves the
restriction.

- **Variants.** Box a byte array with `QVariant.from_QByteArray`. Reading it
  with `QVariant.to_QByteArray` requires an exact metatype match.
  `MetaStorage.fromVariant` initializes storage.
  After `MetaStorage.allocate`, call `QMetaType.construct` before using it.
  [Generic invocation](../tests/qt612/generic-invocation.bend)
- **Images.** `ImageBuffer.new` allocates pixels. `fromBytes` copies them.
  `QImage.fromBufferWithStride` checks dimensions, extent and alignment.
  Image copies retain the buffer. Read-only images detach on write.
  `ImageBuffer.bytes` gives a scoped `MemoryView`.
- **Text.** Use `QStringBuffer` when `QTextStream` retains a mutable string.
  Read and update it with `value` and `replace`. `QTextBoundaryFinder.withWorkingBuffer`
  keeps the text and working storage alive across copies.
- **Shared pointers.** Keep a `Shared_T` holder or a `clone` alive while
  using the pointer from `data`. Releasing the last holder expires its aliases.
- **Form rows.** `QFormLayout.takeRow_2_Int32(layout, row)` returns a
  `TakeRowResult`. Copies share the items. Getters borrow them.
  `takeLabelItem` and `takeFieldItem` transfer ownership or fail with
  `EBUSY` if another copy or field holds the item.
  [Taking a row](../scripts/fixtures/taken-rows.bend)

## Waiting for results

`Future_T.await` processes Qt events. `resultAt` reads a ready copy without
waiting. `takeResult` consumes a completed result across all copies and
watchers and discards any remaining results. An unfinished future gives
`EAGAIN`, an empty result gives `ENODATA` and stored exceptions become
Action errors. [Consuming a result](../scripts/fixtures/future-take.bend)

To stop `QQmlIncubationController.incubateWhile`, set its flag to false.
`incubateWhile_3` also accepts a duration. Zero and −1 mean no overall
deadline. A positive duration limits the wait between Qt creation steps.
Changing the engine's controller during the wait gives `ESTALE`.

## Module-specific limits

- **Charts and graphs.** A series owns its sets and slices after a successful
  append or insert. Use `take` to reclaim them. A graph's `releaseAxis`,
  `releaseTheme`, `releaseInputHandler` and `releaseCustomItem` also return
  ownership. On Linux, run legacy 3D graphs under X11 or Wayland. Qt's
  `offscreen` plugin can crash during construction.
- **3D data.** `QBarDataProxy.rowAt` returns a copy. Both versions of
  `QCustom3DVolume` copy texture bytes to Bend lists, including in queued
  `textureDataChanged` handlers. Use `setTextureData` to trigger the signal.
  Direct emission and forwarding the native pointer are unsupported.
- **Accessibility.** Return a typed `AccessibleFacet` or `AccessibleFacet.none()`
  from `interface_cast`. The binding checks the requested kind and keeps the
  interface alive with the override. [Accessible facets](../scripts/fixtures/accessible-facets.bend)
- **WebView.** Keep the window on the main thread. `QWebView.runJavaScriptWithHandler`
  copies its QVariant result before calling Bend. Direct construction returns
  `ENOTSUP` if the backend plugin is missing or cannot load. Plugin startup
  and QML construction follow Qt's own behavior.

## Qt Quick and RHI

Call `Render.useGuiThread()` **before creating a Quick window** to run Bend
[scene graph handlers](native-factory-lifetimes.md#qt-quick-scene-graph).
Qt selects the graphics backend. Scene graph operations outside a render
handler can fail with `EPERM`. Qt owns jobs passed to `scheduleRenderJob`
and deletes them after running or discarding them.

- **Resources.** A `NativeRenderResource` from `getResource` expires when the
  handler returns. Check both `isValid` and `isNull` before using `unsafeAddress`.
  The backend controls the pointer's lifetime and thread affinity. A mapped
  GPU buffer can expire at frame end. [Video buffers](../scripts/fixtures/video-buffers.bend)
- **Shaders.** Return exactly `combinedImageSamplerCount(binding)` non-null
  textures from `updateSampledImage`. The shader retains them. `configureShaderFile`,
  `configureShaderFileViews` and `configureShader` require a Bend-created
  override. The `QShader` form requires a matching RHI ABI.
- **Frames.** Keep resources on the same RHI. `QRhi.withOffscreenFrame` closes
  any open pass and ends the frame even on failure. The command buffer expires
  at frame end. Native command records can expire at `finish` or a change of
  pass. Use `ExternalContent` for an external pass and call `endExternal`
  before resuming ordinary draw commands. [Frame example](../scripts/fixtures/rhi-lifetimes.bend)
- **Readback.** `readBackBufferAsync` and `readBackTextureAsync` lend the callback
  a temporary `QRhiReadbackResult`. `Fields.data` returns an owning byte array.
  Submitting the batch consumes it. Releasing it first cancels the callback.
  [Qt readback requirements](https://doc.qt.io/qt-6/qrhiresourceupdatebatch.html)
- **Cleanup.** Give `QRhi.addCleanupHandler` a U32 key to replace or remove
  the handler later. Qt chooses the order. During cleanup only the running
  handler can access the RHI's resources. Changing registrations gives
  `EBUSY`. `QRhi.onDestroyed` delivers an `ObjectIdentity`.
