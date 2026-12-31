# Qt convenience adapters

## Child lookup

Search by the class you want back. Each call below searches all descendants
of `root` and returns borrowed handles.

```bend
Qt.QPushButton.findIn(root, "saveButton")
Qt.QPushButton.findAllIn(root, "")
Qt.QPushButton.findAllMatchingIn(root, pattern)
```

`findIn` returns the nearest match or `None{}`. An empty name matches any
name. To search direct children only, use
`Qt.QPushButton.findAllInWith(root, "", Qt.Qt.FindChildOption.FindDirectChildrenOnly())`.
[Child lookup examples](../tests/qt612/child-lookup.bend)

## Application cleanup callbacks

Qt runs `PostRoutine.add` callbacks in reverse registration order when it
destroys the application after Bend's `main` returns.

```bend
def cleanup(message: String) -> Qt.Action(Unit):
  Qt.Action.lift(Unit, IO.print(message))

def registerCleanup() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    registration: Qt.PostRoutine <- Qt.PostRoutine.add(~String, ~cleanup, "Qt is closing")
    return Unit{}
```

The registration survives the Action scope. Cancel it with
`PostRoutine.remove(registration)`, or use `PostRoutine.with` to cancel it
when the body finishes. Explicit removal of an expired registration returns
`ESTALE`.

Cleanup must finish synchronously. The event loop has stopped, so waiting
returns `EWOULDBLOCK`. If a callback fails, Qt still runs the rest. The
failure sets the exit status if `main` succeeded. `IO.exit` skips application
destruction and these callbacks.

## JavaScript singletons

Use `Qml.registerScriptSingleton` to give QML a JavaScript object. Here QML
can read `Settings.darkMode` after `import Example.Settings 1.0`.

```bend
def makeSettings(state: Unit, engine: Qt.QQmlEngine) -> Qt.Action(Qt.QJSValue):
  do Qt.Action<Qt.QJSValue>:
    dark: Qt.QVariant <- Qt.QVariant.fromValue(~Qt.bool(), True{})
    settings: Qt.QVariant <- Qt.QVariant.fromValue(~Qt.variantMap(), [Qt.PairValue{"darkMode", dark}])
    Qt.QJSEngine.toScriptValue(Qt.QQmlEngine.as_QJSEngine(engine), settings)

def registerSettings() -> Qt.Action(Qt.Qml.RegistrationHandle):
  Qt.Qml.registerScriptSingleton(~Unit, ~makeSettings, "Example.Settings", 1, 0, "Settings", Unit{})
```

Qt calls the factory once per engine. Create managed values with the supplied
engine. Returning one from another engine fails with `EXDEV`. To retrieve the
same value from Bend, call
`QQmlEngine.singletonInstance(~QJSValue.arg(), engine, uri, name)`.

The returned `QJSValue` handle keeps the engine alive. Destroying the
registration while an engine uses it fails with `EBUSY`. For QObject
properties and change signals, use [a QObject singleton](bend-qml-types.md#registration-and-ownership).

## QObject interface helpers

For a custom text object, create a `QPyTextObject` with `newOverride()`.
Use `as_QTextObjectInterface` to install the `intrinsicSize` and
`drawObject` handlers. Pass `QPyTextObject.as_QObject(value)` to the
document layout's `registerHandler`.

`QPyQmlParserStatus`, `QPyQmlPropertyValueSource` and the four
`QPyDesigner*Extension` classes work the same way. Install parser handlers
in the QML constructor so `classBegin` runs before QML assigns properties.
[Interface examples](../scripts/fixtures/qobject-interface-helpers.bend)

## Touch event sequences

To simulate a tap, commit the press before sending the release.

```bend
def tap(window: Qt.QWindow) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    device: Qt.QPointingDevice <- Qt.QTest.createTouchDevice()
    +point: Qt.QPoint <- Qt.QPoint.new_2(Qt.Int32{20}, Qt.Int32{30})
    +sequence: Qt.QTest.QTouchEventSequence <- Qt.QTest.touchEvent(window, device)
    Qt.QTest.QTouchEventSequence.press(sequence, Qt.Int32{0}, point)
    pressed: Bool <- Qt.QTest.QTouchEventSequence.commit(sequence)
    Qt.QTest.QTouchEventSequence.release(sequence, Qt.Int32{0}, point)
    released: Bool <- Qt.QTest.QTouchEventSequence.commit(sequence)
    return Unit{}
```

Use `touchWidget` for a QWidget. The `InWindow` and `InWidget` variants of
`press`, `move` and `release` select the coordinate space. `stationary` keeps
a previous touch point. `commitWith(sequence, False{})` skips event processing
after dispatch.

By default, closing the scope commits pending events. The `WithAutoCommit`
factories let you disable that behavior. Qt owns the device. Call `destroy`
to close the sequence early. [Touch examples](../scripts/fixtures/touch-sequences.bend)
