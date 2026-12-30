# Coverage of the generated Qt package

The generator writes `coverage.json` beside `qt.bend`. The report lists the
bindings and exclusions for that build's Qt headers and PySide type systems.

## Read the report

BendHub imports omit the report. You can search `qt.bend` directly or download
the [build archive](https://github.com/Bobini1/bend-qt/actions/workflows/qt-builds.yml?query=branch%3Amaster)
for your [Qt version and target](distributions.md#native-targets). Run these
queries in the directory containing `coverage.json` to find `QProcess`
overloads, skipped signatures and callback registrations.

```sh
jq -r '.generated[] | select(.class == "QProcess") | [.signature, .bend_name] | @tsv' coverage.json
jq '.native_coverage.unique_exclusions[] | select(.owner == "QProcess")' coverage.json
jq -r '.callbacks | (.virtual_methods[], .function_callbacks[]) | [.signature, .bend_name] | @tsv' coverage.json
```

For a virtual override, `virtual_methods` gives the registration function,
such as `QAbstractItemModel.Virtual.data.handle`. For a callback stored by Qt,
`function_callbacks` gives the call that accepts it, such as `QTimer.singleShotWithHandler`.

| Field | What it tells you |
| --- | --- |
| `qt_modules`, `classes`, `native_modules[].coverage` | Which modules and classes the build includes. Charts and DataVisualization have their own header group because some of their C++ names also occur in Graphs. |
| `generated` | The Bend name, argument and result types, native operation and any omitted Qt defaults for each overload. One native operation may have several Bend names, including inherited names. |
| `excluded_classes`, `excluded`, `native_coverage.unique_exclusions` | Why the generator skipped a class or signature. The last field groups inherited copies and lists alternatives where available. |
| `extraction_omissions` | Which declarations Shiboken rejected before the Bend generator saw them. |
| `native_signals`, `callbacks` | Signal arguments, virtual overrides, stored functions and callback exclusions. |

In `qt.bend`, the `# C++:` comment above a definition gives the native
signature and any defaults it supplies. When several C++ overloads take the
same Bend arguments, `merged_overloads` identifies the binding they share.
The shortest overload gets the bare name if it is unique and available.
Other names count the arguments you pass, including the receiver, as in
`QWidget.resize_3(widget, width, height)`. Types break ties, as in
`QTimer.start_2_Int32`. The name lock preserves existing names when Qt adds overloads.
`Qt.Internal` names and `raw_*` effects are generator implementation details.

`full_coverage` is false. To investigate a missing call, start with the
declaring class and C++ signature. The audit explains cases where PySide adds
a Python overload or Qt exposes an internal hook. [API coverage audit](api-coverage-audit.md)

## Values and conversions

| Qt value | What to use in Bend |
| --- | --- |
| Integers and floating point | `Int32{42}` and `Int32.neg(7)` represent 42 and −7. `Int32.word` returns the two's-complement bits. Narrow integer inputs have range checks. `Int64`, `UInt64`, `QCborTag` and `F64` store the low and high words. `F64` preserves double precision for `qreal` and its arithmetic returns Actions. A C++ `float` parameter narrows on the native call. [Numbers](../tests/qt612/numbers.bend) |
| Enums and flags | Each enum keeps its native width. A `QFlags<E>` value uses `E` itself. Combine flags with `.|.`, intersect with `.&.`, toggle with `.^.`, and use `E.without` to clear bits. `E.has` implements Qt's `testFlag`. `E{0}` is the empty set. [Combining flags](../tests/qt612/public-fields.bend) |
| Strings and bytes | Strings and string views copy through UTF-8. `QByteArray.fromBytes` accepts a `List<&2, U32>` of bytes from 0 to 255, including zeros. `toBytes` recovers them. A `QByteArrayView` input borrows a checked `QByteArray` for the call. A returned view becomes an owning copy. [Bytes](../tests/qt612/bytes.bend) |
| Containers | Lists, vectors, string lists and sets use Bend lists. A map or hash uses a list of `PairValue<K, V>`, including in nested containers. Lists keep order and duplicates. Sets drop duplicates, unique maps replace earlier entries with the same key, and multimaps keep them. `QMap` sorts keys. Hashes and sets make no ordering guarantee. `std::optional<T>` uses `Maybe`. [Containers](../tests/qt612/containers.bend) · [Optional values](../tests/qt612/optional.bend) |
| Nullable handles | Pass `Some{object}` or `None{}` for a `Maybe<&2, T>` parameter. Use `Action.requireSome(T, action)` to fail with ENODATA if a required result is missing. [Pointer examples](../scripts/fixtures/pointer-nullability.bend) |
| Output parameters | A single output is returned directly. Multiple outputs use a named record such as `QJsonDocument.fromJson.Result`. The `result` field holds the native return value for a non-void call. Mutable object and value handles change in place. Inputs are checked before Qt runs. If output conversion fails, the binding releases partial copies, but Qt's mutations have already happened. [Output records](../tests/qt612/outputs-extended.bend) |

Use the generated `.with` on an output record or a returned container such as
`List_QUrl` to release its owning value copies. Container cleanup visits all
elements even if a release fails. Borrowed QObjects and input handles retain
their existing owners. A copied model index still depends on its model.
`QPersistentModelIndex` follows Qt's persistent-index rules across structural
edits. Neither index keeps a destroyed model alive. Text edits can also expire
a copied iterator. [Model indexes](../tests/qt612/model-indices.bend) · [Iterators](../tests/qt612/iterators.bend)

### Native storage

- **QVariant and metatypes.** Registered, copyable types have paired conversions such as `QVariant.from_QByteArray` and `QVariant.to_QByteArray`. Reading the value requires the exact native metatype. `MetaStorage.fromVariant` creates initialized, aligned storage. `MetaStorage.allocate` needs a successful `QMetaType.construct` before use. `QGenericArgument.fromStorage` and `QGenericReturnArgument.fromStorage` check type, mutability, initialization and lifetime. [Metatypes](../tests/qt612/metatypes.bend) · [Generic invocation](../tests/qt612/generic-invocation.bend)
- **Images.** `ImageBuffer.new` allocates stable pixels and `ImageBuffer.fromBytes` copies existing bytes. `QImage.fromBufferWithStride` checks the dimensions, extent and scanline alignment. Image copies retain the backing storage. Read-only buffer constructors detach on write. Use `ImageBuffer.bytes` for a scoped `MemoryView`. [Image buffers](../tests/qt612/image-buffers.bend)
- **Text.** Use `QStringBuffer` when `QTextStream` retains a mutable string. Its `value` and `replace` operations use Bend strings. `QTextBoundaryFinder.withWorkingBuffer` keeps the text and working storage alive across copies. [Boundary finders](../tests/qt612/boundary-finders.bend)
- **Shared ownership.** Keep a `Shared_T` holder or a `clone` alive while using the borrowed pointer from `data`. Releasing the last holder expires its aliases. To take a form row by index, call `QFormLayout.takeRow_2_Int32(layout, row)`. Copies of `TakeRowResult` share ownership of the items. Field getters borrow them. `takeLabelItem` and `takeFieldItem` transfer ownership, or fail with `EBUSY` while a copy or another field still holds the item. [Shared pointers](../tests/qt612/shared.bend) · [Taken rows](../scripts/fixtures/taken-rows.bend)
- **Futures.** `Future_T.await` pumps the Qt event loop. `resultAt` reads a ready copy without waiting. `takeResult` consumes a completed result, including a move-only value, across all copies and watcher aliases. It discards any remaining results. An unfinished future gives `EAGAIN`, an empty result gives `ENODATA`, and stored exceptions become Action errors. [Futures](../tests/qt612/futures.bend) · [Consuming a result](../scripts/fixtures/future-take.bend)
- **QML incubation.** Pass a flag to `QQmlIncubationController.incubateWhile` and store false in it to stop waiting. The `incubateWhile_3` overload also takes a duration. Zero and −1 mean no overall deadline. A positive duration limits the wait between Qt creation steps. Changing the engine/controller association during the wait gives `ESTALE`. [Incubation](../tests/qt612/incubation.bend)

## Native limits

A QObject upcast or checked `Derived.cast(object)` gives another handle to
the same object. A value-class upcast to a copyable base returns an Action
that allocates an owning base copy. A const getter can give a read-only
handle. Mutation then fails with `EPERM` until a mutable native getter
establishes a writable alias. A pure upcast preserves that restriction.
[Ownership](../tests/qt612/ownership.bend)

Chart series own their sets and slices after a successful append or insert.
Use `take` to get ownership back. A graph's `releaseAxis`, `releaseTheme`,
`releaseInputHandler` and `releaseCustomItem` also return ownership to the caller.
On Linux, use a window platform such as X11 or Wayland for the legacy 3D graphs.
Qt's `offscreen` plugin can crash during construction. [Charts and 3D graphs](../scripts/fixtures/legacy-charts.bend)

`QBarDataProxy.rowAt` returns a copy. Both versions of `QCustom3DVolume` copy
texture bytes into Bend lists, including for queued `textureDataChanged` handlers.
Use `setTextureData` to trigger the notification. Direct emission and forwarding
the native pointer to another slot are unsupported. [Texture snapshots](../tests/qt612/volume-data.bend)

Memory views follow their native backing. A mapped GPU buffer can expire when
the frame ends. The binding excludes opaque video sampler formats and native
planes whose backing storage it cannot identify. [Video buffers](../scripts/fixtures/video-buffers.bend)

Bend handlers run on the main thread. Accessing an object that belongs to
another thread can fail with `EXDEV`. If Qt calls a virtual method from
another thread and needs its result, that thread can block until the Bend
handler returns. Qt Quick uses the native implementation on its render
thread. To run Bend scene-graph handlers, use Qt Quick's main-thread render
loop. [Embedding and threading](embedding.md)

## Application examples

- [Widget Gallery](../examples/gallery/main.bend) builds the controls and layouts in Bend.
- [File System Explorer](../examples/filesystemexplorer/main.bend) browses local files with Qt Quick.
- [Wearable](../examples/wearable/main.bend) launches the QML watch interface from Bend.

## Integration tests

| Feature | What the program checks |
| --- | --- |
| Bend objects in QML | QML creates a `Card`, changes its attached label and reads that label alongside the title and extension property initialized in Bend. [Creatable QML classes](../tests/qt612/qml-creatable.bend) |
| Signals | A handler receives a borrowed QObject. The test checks that the object survives the call, then tests disconnection and stale handles. [Object signals](../tests/qt612/object-signals.bend) |
| Item models | Qt and QML edit a range model. The program reads back the cells and checks the row and column edits. [Range models](../scripts/fixtures/range-model-versions.bend) |
| Qt Quick materials | A pixel check catches changes to shader uniforms or blending. A second test checks per-draw state when Qt reuses a shader. [Material rendering](../scripts/fixtures/scenegraph-material-render.bend) · [Material instances](../scripts/fixtures/scenegraph-material-instances.bend) |
| Renderer resources | The shader test checks the length and ownership of texture arrays. The window test checks that releasing one renderer view leaves the other usable. [Sampled images](../scripts/fixtures/sampled-images.bend) · [Renderer views](../scripts/fixtures/renderer-interface-views.bend) |
| Asynchronous QML images | A Bend-defined response returns a prepared image. The test also cancels a pending request and checks cleanup. [Image provider](../scripts/fixtures/async-image-provider.bend) |
| Native image plugins | Qt loads a prebuilt C++ image plugin and decodes an image. Bend checks the pixel color. [Plugin consumer](../scripts/fixtures/native-image-plugin.bend) |
| Module retention | Consumer programs build from a fresh Hub cache and load their QML imports against the selected Qt runtime. [Distribution checks](../scripts/check-qt-distribution-package.py) |
| Designer forms | Find the OK button by class and object name with `QPushButton.findIn(root, "okButton")`. [Child lookup example](../tests/qt612/child-lookup.bend) · [Search options](qt-convenience-apis.md#child-lookup) |
| Accessibility | An `interface_cast` handler returns a typed `AccessibleFacet` or `AccessibleFacet.none()`. The binding checks the requested kind and retains the specialized interface while its override lives. [Accessible facets](../scripts/fixtures/accessible-facets.bend) |
| WebView | `QWebView.runJavaScriptWithHandler` copies its QVariant result before calling Bend. Keep the native window on the main thread. A direct constructor returns `ENOTSUP` for a missing or unloadable backend plugin. Startup inside the plugin and QML construction follow Qt's own behavior. [WebView callbacks](../scripts/fixtures/webview-callbacks.bend) |

### Qt Quick and RHI

Call `Render.useGuiThread()` **before creating a Quick window** to run Bend
rendering handlers in Qt's basic render loop. Qt still selects the graphics
backend. A scene-graph operation outside a render handler can fail with
`EPERM`. Qt owns jobs passed to `scheduleRenderJob` and deletes them after
running or discarding them. [QML and pixels](../tests/qt612/quick.bend) ·
[Scene-graph callbacks](../tests/qt612/scenegraph-callbacks.bend) · [Render jobs](../tests/qt612/render-jobs.bend)

- **Renderer resources.** `getResource` returns a scoped `NativeRenderResource` that expires when the originating render handler returns. A valid handle can contain a null native pointer. Check `isValid` and `isNull` before using `unsafeAddress`. The backend still controls the pointer's lifetime and thread affinity. [Resource query and expiry](../tests/qt612/scenegraph-callbacks.bend)
- **Shaders.** An `updateSampledImage` handler returns exactly `combinedImageSamplerCount(binding)` non-null textures. The binding validates the entire list before updating the native array. The shader retains new textures. `configureShaderFile`, `configureShaderFileViews` and `configureShader` require a Bend-created shader override. The `QShader` form requires the matching RHI ABI. [Sampled images](../scripts/fixtures/sampled-images.bend)
- **Frames and commands.** Use `QRhi.newNull()` for CPU-side checks, or create a backend such as GLES2. Resources retain their RHI and descriptors retain their resources. Mixing RHI instances fails. `QRhi.withOffscreenFrame` lends the command buffer to its body, closes an open pass and ends the frame on success or failure. A body error wins if cleanup also fails. Explicit destruction during a frame fails, and scoped release can defer it. Command buffers expire at frame end. Native command records can expire earlier, including at `finish` or a change of pass. Start an external pass with `ExternalContent` and finish external recording with `endExternal` before issuing ordinary draw commands. [Frame and resource examples](../scripts/fixtures/rhi-lifetimes.bend)
- **Readback.** `readBackBufferAsync` and `readBackTextureAsync` deliver a temporary `QRhiReadbackResult` on completion. Its `Fields.data` getter gives an owning byte array. Submitting the batch consumes its handle. Releasing it before submission cancels the callback and returns the batch to Qt's pool. Format, transfer flags, sample count and backend capability still have to satisfy Qt's readback rules. [Qt readback contract](https://doc.qt.io/qt-6/qrhiresourceupdatebatch.html)
- **Cleanup.** Register a U32 key with `QRhi.addCleanupHandler` to replace or remove that handler later. Unkeyed handlers stay registered. Qt chooses the callback order. During cleanup, only the running handler may access that RHI's resources, and changing registrations gives `EBUSY`. `QRhi.onDestroyed` delivers an `ObjectIdentity`. [RHI cleanup](../scripts/fixtures/rhi-cleanup.bend)

## Current verification

After a production build, this command reads the primary extraction, measured
C++ type traits and Shiboken logs. It writes the results to
`build/qt612/remaining-native-gaps.json`. Groups with separate headers have
their own reports under `native_modules[].coverage`. [Audit script](../scripts/audit-qt-native-coverage.py)

```sh
python3 scripts/audit-qt-native-coverage.py --work build/qt612
```

To test a regenerated Linux x86-64 bundle, run the command below. Include
`--reject-system-qt` when the system has a conflicting Qt version. Omit it
when system Qt matches 6.12.0.

```sh
python3 scripts/check-qt612.py --bundle --generator-checks --reject-system-qt
```

The check builds consumer programs with an empty Hub cache and runs them
against Qt. It tests object lifetimes, callbacks, conversions and QML, and
records the package identity in `build/qt612/check/receipt.json`. For another
target, use the receipt from its [CI run](maintainer-workflow.md#continuous-integration).
Hardware, graphics drivers and external services need tests on the systems that
provide them. [Maintainer workflow](maintainer-workflow.md) · [Action proofs](action-proofs.md)
