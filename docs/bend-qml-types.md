# Bend types in QML

A schema describes a native QObject subclass. Construct an instance with
`ObjectType.new`, or register the schema under a QML module name so QML can
construct it. Here `Card` has a title, and `DetailedCard` inherits that title
and adds a detail string.

```bend
def title() -> Qt.Property:
  Qt.Property.define("title", Qt.string())

def Card() -> Qt.ObjectType:
  Qt.QObject.define("ExampleCard", [title()])

def DetailedCard() -> Qt.ObjectType:
  Qt.ObjectType.derive(~Card(), "ExampleDetailedCard", [
    Qt.Property.define("detail", Qt.string())])

def initialize(state: Unit, card: Qt.ObjectType.Instance(Card())) -> Qt.Action(Unit):
  Qt.ObjectType.set(~Card(), ~title(), card, "Initialized in Bend")
```

Inside an Action block, register `Card` and install the initializer before
loading the QML component.

```bend
registration: Qt.Qml.Registration(Card()) <- Qt.Qml.registerType(~Card(), "Bend.Cards", 1, 0, "Card")
Qt.Qml.handleCreate(~Card(), ~Unit, ~initialize, registration, Unit{})
```

The initializer runs after native construction and before QML evaluates its
bindings, so `caption` starts with the value `"Initialized in Bend"`.

```qml
import QtQml
import Bend.Cards 1.0

Card { property string caption: title }
```

An initializer can also install accessor, method and virtual handlers.
[Complete Card example](../tests/qt612/qml-creatable.bend)

## Native bases and typed members

- Call `QQuickItem.define` to make your class a `QQuickItem` subclass. Other
  subclassable QObject classes have their own `.define`. Use
  `Base.newAs(~schema, ...)` to select a native constructor.
  For QML construction with a nondefault constructor, install
  `Qml.handleConstructor` and construct the instance with `Base.newAs`.
- A Bend function that expects a `Card` takes `ObjectType.Instance(Card())`.
  `ObjectType.asNativeBase` exposes the selected native base, and
  `ObjectType.cast(~Card(), object)` checks the schema at runtime. Both views
  share the object's ownership. `ObjectType.arg(~Card())` declares a typed
  reference. For recursive declarations use `ObjectType.reference(name)`
  or `ObjectType.nullableReference(name)` if the reference can be empty.
  Define the class before passing a nonnull reference. Give each schema a unique
  class name. Native names are reserved.
- Use `ObjectType.withSignals` and `withMethods` to add typed members. A
  `Method.define(name, arguments, result)` accepts the same type descriptors
  as properties. See the [property guide](property-system.md) for descriptor
  and storage types. Use `unit()` for a void result. Install its handler with
  `ObjectType.handle` and call it from QML as `object.method(args)`. Methods
  and accessors answer synchronously. Nonvoid results need owning copies.
  Native method output assignment also requires an assignable result type.
  Newly created objects returned by a member handler move into the caller's
  scope, including objects inside QVariant containers. Borrowed objects keep
  their owner.
  [Named methods and singleton example](../tests/qt612/qml-types.bend)
- Use `ObjectType.withEnums` to attach a qualified `Enum.define` declaration.
  `Enum.arg` preserves its identity for properties, methods and signals. A
  registered class exposes keys as `Card.Status.Ready` or `Card.Ready`. Qt
  6.12 QML constant lookup truncates wide values to 32 bits. Bend and native
  metadata preserve all 64 bits. [Runtime enum example](../scripts/fixtures/runtime-enums.bend)

## Registration and ownership

| What QML needs | Registration |
| --- | --- |
| An element it can construct | `Qml.registerType` |
| A named type whose instances Bend supplies | `Qml.registerUncreatable` takes the reason shown on attempted construction. |
| A type returned by another property | `Qml.registerAnonymous` makes it recognizable without declaring an element name. |
| A name reserved for an unavailable element | `Qml.registerUnavailable` takes the diagnostic to display. |
| One existing instance for one engine | `Qml.registerSingletonInstance` |
| One instance created for each engine | `Qml.registerSingleton` uses the default constructor. `registerSingletonFactory` accepts a Bend factory. |
| A composite element implemented in QML | `Qml.registerSource` |

`Qml.registerType` returns a `Qml.Registration(schema)` handle. Use it to
install an initializer. Each instance has its own handle. When a scope releases
a registration, engines already using it retain it until they are destroyed.
A singleton factory returns an unparented object or an engine child, and the
engine takes ownership.
`registerUnavailable` and `registerScriptSingleton` return a schema-free
`RegistrationHandle`. `registerSource` and `ValueType.register` return Qt type
IDs. [Registration examples](../scripts/fixtures/qml-registration-modes.bend)

Use `registerTypeRevision` or `registerTypeVersionRevision` to expose selected
member revisions. Qt 6.12 records singleton revisions but ignores member
revision filtering in JavaScript singleton property lookup. Immutable schemas
live for the process lifetime because Qt can retain their metadata.

## Attached and extension types

`ObjectType.withAttached` adds attached properties such as `Card.label`.
`ObjectType.withExtension` adds members such as `card.detail`. The default
factory constructs the declared class. For custom construction,
`Qml.handleAttached` and `handleExtension` receive the target object and return
a typed instance. The result becomes the target's child before the callback
scope closes. Bend can retrieve the same instance with `Qml.attached` or
`Qml.extension`.

A `QQmlPropertyMap` can be a creatable or attached class. Use `new` or
`newAs` so its open metadata is constructed on the schema. Qt cannot expose
that metadata as a QML extension. Singletons support extensions, while Qt's
singleton registration ABI has no attached-type factory.
