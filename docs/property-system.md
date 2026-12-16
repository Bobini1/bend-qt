# Qt properties

Declare a property with `Property.define(name, descriptor)`, `readOnly` or
`constant`. The descriptor determines its Bend type and native Qt metatype.
Pass the declaration to the QObject schema. Reading or writing the property
on an instance returns an `Action`, as does installing a handler.
[Declare a class with a property](bend-qml-types.md)

## Property attributes

These modifiers set [Qt property attributes](https://doc.qt.io/qt-6/properties.html).

| Qt attribute | Bend API | Behavior |
| --- | --- | --- |
| `READ` | `Property.get`, `handleGetter` | Reads the declared type. |
| `WRITE` | `Property.set`, `handleSetter` | Writes the declared type. |
| `MEMBER` | `Property.readStorage`, `writeStorage` | Accesses the property's backing value directly, including inside accessors. |
| `RESET` | `Property.withReset`, `handleResetter`, `reset` | Bend, native reset and QML assignment of `undefined` invoke the reset handler. A missing handler gives ENOSYS. |
| `NOTIFY` | Default `<name>Changed()`, `withNotify`, `withoutNotify`, `notify` | An explicit signal takes zero arguments or the new value. |
| `REVISION` | `Property.withRevision`, `withVersionRevision` | Selects a minor revision or a major/minor pair. Each segment ranges from 0 to 254. |
| `DESIGNABLE` | `Property.withDesignable` | Controls visibility in design tools. Defaults to true. |
| `SCRIPTABLE` | `Property.withScriptable` | Controls exposure to scripting tools. Defaults to true. |
| `STORED` | `Property.withStored` | Tells persistence tools to save the property independently. Defaults to true. |
| `USER` | `Property.withUser` | Selects the property found by `QMetaObject.userProperty`. |
| `BINDABLE` | `Property.withBindable`, `bind`, `handleBinding`, `unbind`, `hasBinding` | Qt tracks binding dependencies using the declared metatype. |
| `CONSTANT` | `Property.constant` | Initialize storage before its first ordinary read. A constant has no setter or change signal. |
| `FINAL` | `Property.withFinal` | Prevents a derived declaration from overriding the property. |
| `VIRTUAL` | `Property.withVirtual` | Declares that derived classes may override the property. |
| `OVERRIDE` | `Property.withOverride` | Overrides a virtual property of the same name on the base. |
| `REQUIRED` | `Property.withRequired` | QML rejects construction when the property is missing. |

Boolean modifiers take the property and a `Bool`. For example,
`Property.withStored(property, False{})` tells persistence tools to skip
the property. Getters, setters and notifications still work.

Inside a setter, `writeStorage` emits the change signal when the value changes.
If you keep the value in your own storage, call `Property.notify` after changing
it. [Custom accessors](../tests/qt612/properties.bend)

An internal write or binding can update a read-only property.
[Binding examples](../scripts/fixtures/property-bindings.bend)

## Values, references and storage

- **Native values.** Use an owning descriptor for a stored value. A copyable
  class without a default constructor starts uninitialized, as does arbitrary
  Bend Data. Reads give ENODATA until a getter or storage supplies the value.
  A QVariant starts invalid. Native bindable values also need copy assignment.
  Borrowed string and byte views have no owning property descriptor.
- **Pointers.** `QObject.arg()` and `ObjectType.arg(~schema)` preserve the
  declared pointer type. A stored QObject reference is borrowed. Use
  `QObject.nullableArg()` or `ObjectType.nullableArg(~schema)` for a property that
  can be empty. A null read returns `None{}` for these descriptors and fails for a
  required reference. Containers holding deleted references fail with ESTALE.
  For a copyable non-QObject class represented by a pointer, `Class.arg()`
  preserves pointer identity and `Class.valueArg()` stores a copy.
  `QCommandLineOption.arg()` declares `QCommandLineOption*`, while
  `QCommandLineOption.valueArg()` declares `QCommandLineOption`. Both use the
  same Bend handle type. Classes already represented as values use `arg()` for a copy.
- **Opaque data and containers.** `Qt.arg(~Payload)` carries typed Bend Data
  that QML can retain and forward. Use a QObject, a registered QML value type
  or a QVariant map to expose fields. Enum, flag and container descriptors retain
  their exact native metatype. `QVariant.fromValue` and `toValue` box and
  recover a value using its descriptor. A mismatched metatype fails. Boxing a
  QObject in a QVariant retains the reference for that variant's lifetime.
  Native deletion can still invalidate it.
  [Generic QVariant examples](../scripts/fixtures/generic-variants.bend)

## QML list properties

Use `list(~element)` for a `QList` value. QML reads it as an array, so it
can serve as a `Repeater` or `ListView` model. Assign a new list to notify
bindings. Elements can be native values, QObject references, Bend-declared
types or nested lists. [List models](../scripts/fixtures/list-models.bend)

Use `Property.qmlList` for a `QQmlListProperty` of QObject children or
references. Declaring it as the default property lets QML populate the list
with nested elements.

```bend
def Guest() -> Qt.ObjectType:
  Qt.QObject.define("Guest", [])

def guests() -> Qt.Property:
  Qt.Property.qmlList("guests", Qt.ObjectType.arg(~Guest()))

def Party() -> Qt.ObjectType:
  Qt.ObjectType.withDefaultProperty(
    Qt.QObject.define("Party", [guests()]), "guests")
```

`Property.get` returns a typed `QmlListView` into the native storage. The
property is read-only by default. You can still add a guest with
`ListProperty.append`. Use `count`, `at`, `replace`, `removeLast` and `clear`
on the same list. Indices and counts use `Int64`. If you install an append handler,
call `appendStorage` inside it to update the list without calling the handler
again. The other operations also have handlers and direct storage access.
`withAppend`, `withCount` and the corresponding modifiers control which
callbacks Qt can call. Qt can synthesize replacement or removal from other operations.

The native storage retains elements until removal or replacement. A copied or
queued view retains its owner and checks for native deletion. Use
`QmlListView.reference` to obtain a `QQmlListReference`, and `QmlListView.with`
or `release` for scoped or explicit cleanup. Use the `qmlList(elementDescriptor)`
descriptor to carry such a view in signals, methods or a QVariant.
[Typed list operations and callbacks](../scripts/fixtures/qml-list-properties.bend)

## Dynamic QObject properties

Use `QObject.setProperty` to add a named QVariant to an existing object.
Read it with `property` and list the names with `dynamicPropertyNames`. When Qt
adds a dynamic property, the Action succeeds and returns `False`. Qt delivers
a `QDynamicPropertyChangeEvent` for changes.
Dynamic properties sit outside the class's static `QMetaProperty` table.

A stored dynamic QVariant can depend on external data or borrowed pointers.
Reading it after the referenced QObject or native metadata expires gives
ESTALE. You can replace or remove the stale value. Replacing it leaves earlier
QVariant copies with their original references. [Dynamic property examples](../scripts/fixtures/dynamic-properties.bend)
