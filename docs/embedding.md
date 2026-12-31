# Embedding Qt in a Bend program

Qt and Bend share the process main thread. For example, when a Qt view asks a
Bend-defined model for a value, the Bend handler runs on the spot and returns
the value to the view. [Using the bindings](../packages/README.md)

## Distribution through BendHub

Bend 2.0.40 packages reachable foreign source files with the Bend modules that
import them. Its native compiler splices the imported C into the application.
[Bend publisher](https://github.com/bendlang/bend/blob/v2.0.40/bend2/main.ts#L828)

The generator compiles the C++ wrappers, including the Qt inline methods and
templates they use, on the maintainer's machine. It embeds the resulting binary
in a C effect, so a consumer only needs to build with `bend main.bend -o app`.
[Build the bindings](../generator/README.md)

## The packaged C effects

`qt.c` contains the base binding and the request layout. Optional groups use separate
`qt-<Group>.c` files so Bend links the groups a program reaches. During generation,
the backend checks each native image's dependencies, exports and relocations.
Each package carries the Qt runtime for its [target OS and CPU](distributions.md#native-targets).

On the first call, the effect locates Qt and checks the exact version.
[Bundled runtime and replacement](distributions.md#bundled-runtime-and-replacement)
describes how it chooses the Qt installation. The effect extracts the group's
binary into a private cache, loads it, then resolves `bqt_abi_start`,
`bqt_abi_call` and `bqt_abi_stop`. The library stays loaded until process exit.
[Shared ABI](../generator/templates/abi.h)

## Startup

The first effect starts the binding runtime. A loader failure returns `ELIBACC`
with a diagnostic on this and subsequent calls.

Set any pre-construction options, then create one application. A
`QCoreApplication` is enough for JavaScript and QML engines. Use
`QGuiApplication` for windows or `QApplication` for widgets. Creating an
engine or widget too early fails with `ENXIO`. Creating a second application
fails with `EEXIST`.

Call `QCoreApplication.quit()` to end the event loop. The runtime destroys
the application at shutdown. Reparenting it or calling `destroy` or
`deleteLater` on it fails with `EPERM`, even through a `QObject` handle.
[Button and timer example](../tests/qt612/main.bend)

## Actions and ownership

Qt calls return `Action(A)`. Compose them in a `do Qt.Action<T>` block and use
`IO.try(A, Qt.run(A, action))` at the application boundary. The first failure
stops the block. `Qt.run` releases owned handles and disconnects connections in
reverse acquisition order on both success and returned failure. Inside a block,
use `Action.attempt` to inspect an error or `Action.finally` to register cleanup.
[Working with actions](../tests/qt612/actions.bend) · [Proof boundary](action-proofs.md)

Use `Qt.scoped(A, action)` for a shorter lifetime, or `Type.with(A, acquire, body)`
to release one resource as soon as its body returns. If the body and cleanup both
fail, the body error wins. Scope cleanup accepts an already-destroyed handle
(`ESTALE`). Explicit `destroy` and `disconnect` report that error. Use these
scopes for owned results. A handle from a borrowed getter still belongs to its
owner. Finish any work using it before the owner can release it.

To keep an acquisition beyond its current automatic scope, call
`Type.moveToParentScope(value)`, or take responsibility for releasing it with
`Type.detachFromScope(value)`. These operations leave Qt parenting and explicit
`Type.with` cleanup in place. [Scope examples](../scripts/fixtures/action-scopes.bend)

A parent owns its QObject children. Destroying the parent invalidates their
handles. Some setters also keep objects alive. For example, after
`QPushButton.setMenu`, releasing the Bend-owned menu defers deletion while the
button still uses it. Explicitly destroying a retained object fails with `EBUSY`,
and destroying a Qt-owned object fails with `EPERM`. Copying a handle gives you
another reference to the same object. [Ownership](../tests/qt612/ownership.bend) ·
[Parenting and retention](../tests/qt612/retention-parent.bend) · [Ownership of factory results](native-factory-lifetimes.md)

For widgets, use `QPushButton.setParent_2_Maybe_QWidget(button, Some{parent})`
or pass `None{}` to detach. The inherited `_Maybe_QObject` overload also checks
that the parent is a widget. Calling `QObject.setParent` on an upcast widget
returns `EINVAL`. [Widget parenting and resets](../scripts/fixtures/widget-parenting.bend)

## One thread

Outside a Qt event loop, Bend schedules its own work. Entering `exec` or calling
`processEvents` lets Qt dispatch timers, input and repaints. Inside the loop,
the binding installs a `QSocketNotifier` for each file descriptor Bend is waiting on
and a single-shot `QTimer` for the nearest deadline. When a descriptor is ready
or the timer fires, the binding resumes Bend computations until they next wait.
A long computation that never enters Qt's dispatcher delays Qt events.

## Handlers

Qt runs the handler inline, so it can call other Qt methods before returning.
Object arguments are borrowed for the call. Copy a value argument if it must
outlive the handler. A signal can lend mutable storage, as when a network handler
fills in a QAuthenticator before returning.

| Handler outcome | What Qt and the caller observe |
| --- | --- |
| Returns a value | Qt receives the result before the call completes. A virtual method with mutable reference outputs uses a generated reply record. |
| Returns a failure | The active Bend-started Qt operation receives the first failure, including its code and message. A running binding-managed wait or event loop exits. |
| Requests `Qt.Virtual.base` | Qt runs the base implementation. A pure virtual with no implementation fails the operation with ENOSYS. |
| Parks | A void handler can resume later. A call requiring an immediate result fails with EWOULDBLOCK. A handler that finishes without a required answer yields ENODATA. |

### Connecting signals

Use `Signal.connectStateless` when the handler only needs the signal
arguments. A `~handler` cannot capture local variables. If it needs a widget
or another `Data` value, pass it as state with `Signal.connect`.
[Gallery](../examples/gallery/main.bend) uses both forms.

```bend
style_connection: Qt.Connection <- Qt.Signal.connectStateless(
  ~Qt.QComboBox.textActivated(), ~change_style, styles)
connection: Qt.Connection <- Qt.Signal.connect(
  ~Qt.QTimer.timeout(), ~Qt.QProgressBar, ~progress_tick, timer, bar)
```

`change_style` receives the selected name. For a signal with no arguments
and no state, pass an action such as `~pointer_help()`.

With `connect`, the handler receives a copy of the state first, followed by
the signal arguments. The timer supplies no arguments, so `progress_tick`
receives just the progress bar. Use `Signal.emit` with the same declaration
to [emit a signal](../tests/qt612/custom-signals.bend).

### Virtual methods and stored functions

- Create an override with `Type.newOverride`, then register it with
  `DeclaringClass.Virtual.method.handle(~S, ~handler, object, state)`.
  [Model overrides](../tests/qt612/callbacks.bend) · [Mutable reference results](../tests/qt612/mutable-callbacks.bend)
- For a [stored function](../scripts/fixtures/function-callbacks.bend), use the
  method's `WithHandler` form. Qt retains the handler until it releases the function.

See also [Bend types in QML](bend-qml-types.md) and
[message handlers](../scripts/fixtures/message-handlers.bend).

## Other threads

- Cross-thread signals queue delivery to the Qt main loop. A synchronous virtual or runtime-defined property call from a worker can block waiting for the main thread. The main thread must be dispatching events for that call.
- Ordinary QObject operations enforce thread affinity and can return EXDEV. If a virtual call cannot reach the main thread, Qt uses the base implementation or a default for a pure virtual.
- Call `Render.useGuiThread` before creating a Quick window to run Bend scene-graph handlers. On a render thread, Qt uses the native base implementation.
- Worker-thread log messages go to the previous message handler. Releases from a worker are queued for Bend on the main thread.

## Shutdown

Returning from Bend's main triggers Qt teardown before C library exit handlers. Teardown
drains deferred deletions, disconnects handlers and releases owned objects. Qt post routines
can run during application destruction. `IO.exit` and fatal termination bypass normal
teardown. Set `BEND_QT_CHECK_SHUTDOWN=1` to check for owned entries left at exit.
[Application cleanup callbacks](qt-convenience-apis.md#application-cleanup-callbacks)

## Bend runtime interface

When upgrading Bend, check how the interpreter invokes closures, copies handler
state and resumes waiting IO. The Action proofs cover returned results and
composition. The scheduler needs a native integration test. [Proof boundary](action-proofs.md)

Also check where Bend emits imported C relative to `main`. The effect wraps
that entry point so it can tear down Qt after Bend returns.
[Effect implementation](../generator/templates/effects.c)
