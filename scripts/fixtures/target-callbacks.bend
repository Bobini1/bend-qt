import Base
import ../../packages/qt612/qt.bend as Qt

def require(ok: Bool, message: String) -> Qt.Action(Unit):
  match ok:
    case True{}: Qt.Action.pure(Unit, Unit{})
    case False{}: Qt.Action.fail(Unit, 1, message)

def text_property() -> Qt.Property:
  Qt.Property.define("text", Qt.string())

def Extension() -> Qt.ObjectType:
  Qt.QObject.define("BendTargetExtension", [text_property()])

def ItemType() -> Qt.ObjectType:
  Qt.ObjectType.withExtension(Qt.QObject.define("BendTargetObject", []), Extension())

def initialize(state: Unit, item: Qt.ObjectType.Instance(ItemType())) -> Qt.Action(Unit):
  Qt.QObject.setObjectName(Qt.ObjectType.as_QObject(~ItemType(), item), "initialized by Bend")

def changed(observer: Qt.QObject, value: String) -> Qt.Action(Unit):
  Qt.QObject.setObjectName(observer, value)

def require_stale(result: Result<&1, &1, U32 & String, Unit>) -> Qt.Action(Unit):
  match result:
    case Fail{(code, message)}: require(U32.is_eq(code, 116), "Unexpected stale connection error: " ++ message)
    case Done{unit}: Qt.Action.fail(Unit, 1, "Disconnected the same connection twice")

def checks() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +registration: Qt.Qml.Registration(ItemType()) <- Qt.Qml.registerType(~ItemType(), "Bend.Target", 1, 0, "ItemType")
    Qt.Qml.handleCreate(~ItemType(), ~Unit, ~initialize, registration, Unit{})
    +engine: Qt.QQmlEngine <- Qt.QQmlEngine.new()
    +component: Qt.QQmlComponent <- Qt.QQmlComponent.new_2_Maybe_QObject(engine, None{})
    source: Qt.QByteArray <- Qt.QByteArray.fromUtf8("import Bend.Target 1.0\nimport QtQml.Models\nItemType { property ListModel rows: ListModel { ListElement { label: 'set from QML' } }; text: rows.get(0).label }")
    url: Qt.QUrl <- Qt.QUrl.new()
    Qt.QQmlComponent.setData(component, source, url)
    ready: Bool <- Qt.QQmlComponent.isReady(component)
    require(ready, "QML could not instantiate the registered type")
    +root: Qt.QObject <- Qt.Action.requireSome(Qt.QObject, Qt.QQmlComponent.create_2_Maybe_QQmlContext(component, None{}))
    name: String <- Qt.QObject.objectName(root)
    require(String.eq(name, "initialized by Bend"), "QML missed the Bend initializer")
    item: Qt.ObjectType.Instance(ItemType()) <- Qt.ObjectType.cast(~ItemType(), root)
    extension: Qt.ObjectType.Instance(Extension()) <- Qt.Qml.extension(~ItemType(), registration, item)
    text: String <- Qt.ObjectType.get(~Extension(), ~text_property(), extension)
    require(String.eq(text, "set from QML"), "QML did not set the Bend extension property")
    +observer: Qt.QObject <- Qt.QObject.new()
    +connection: Qt.Connection <- Qt.Signal.connect(~Qt.QObject.objectNameChanged(), ~Qt.QObject, ~changed, root, observer)
    Qt.QObject.setObjectName(root, "delivered by Qt")
    heard: String <- Qt.QObject.objectName(observer)
    require(String.eq(heard, "delivered by Qt"), "Bend did not receive Qt's signal argument")
    Qt.Connection.disconnect(connection)
    stale: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.Connection.disconnect(connection))
    require_stale(stale)
    Qt.Action.lift(Unit, IO.print("QT612_TARGET_CALLBACKS_OK native_signal=1 qml_constructor=1 qml_extension=1"))

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, Qt.QApplication.with(Unit, Qt.QApplication.new(), app => checks())))
