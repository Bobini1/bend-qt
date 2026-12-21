import Base
import ../../packages/qt612/qt.bend as Qt

def require(ok: Bool, message: String) -> Qt.Action(Unit):
  match ok:
    case True{}: Qt.Action.pure(Unit, Unit{})
    case False{}: Qt.Action.fail(Unit, 1, message)

def rejected(-A: Type, expected: U32, result: Result<&1, &1, U32 & String, A>) -> Qt.Action(Unit):
  match result:
    case Fail{(code, message)}:
      require(U32.is_eq(code, expected), "Wrong application lifecycle error: " ++ message)
    case Done{value}:
      Qt.Action.fail(Unit, 1, "Binding application lifecycle was not protected")

def delete_slot() -> Qt.Method:
  Qt.Method.define("deleteLater", [], Qt.unit())

def Engine() -> Qt.ObjectType:
  Qt.QQmlEngine.define("BendTestEngine", [])

def parent_case(+application: Qt.QCoreApplication, +parent: Qt.QObject) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    reparent: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QObject.setParent(Qt.QCoreApplication.as_QObject(application), Some{parent}))
    rejected(Unit, 1, reparent)
    inherited: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QCoreApplication.setParent(application, Some{parent}))
    rejected(Unit, 1, inherited)
    destruction: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QCoreApplication.destroy(application))
    rejected(Unit, 1, destruction)
    deferred: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QCoreApplication.deleteLater(application))
    rejected(Unit, 1, deferred)
    +object: Qt.QObject = Qt.QCoreApplication.as_QObject(application)
    alias_delete: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QObject.deleteLater(object))
    rejected(Unit, 1, alias_delete)
    connection: Result<&1, &1, U32 & String, Qt.Connection> <- Qt.Action.attempt(Qt.Connection, Qt.Signal.connectMethod(~Qt.QObject.destroyed(), ~delete_slot(), parent, object))
    rejected(Qt.Connection, 1, connection)
    Qt.QCoreApplication.sendPostedEvents_2(None{}, Qt.Int32{Qt.QEvent.Type.word(Qt.QEvent.Type.DeferredDelete())})
    Qt.QCoreApplication.release(application)
    owner: Maybe<&2, Qt.QObject> <- Qt.QCoreApplication.parent(application)
    require(Maybe.is_none(&2, Qt.QObject, owner), "Rejected adoption changed the application parent")
    alias: Qt.QCoreApplication <- Qt.Action.requireSome(Qt.QCoreApplication, Qt.QCoreApplication.instance())
    require(U32.is_eq(Qt.QCoreApplication.word(alias), Qt.QCoreApplication.word(application)), "Releasing borrowed application changed its identity")

def demo() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +application: Qt.QCoreApplication <- Qt.Action.requireSome(Qt.QCoreApplication, Qt.QCoreApplication.instance())
    Qt.QObject.with(Unit, Qt.QObject.new(), parent => parent_case(application, parent))
    Qt.QJSEngine.with(Unit, Qt.QJSEngine.new(), engine => Qt.Action.pure(Unit, Unit{}))
    Qt.QQmlEngine.with(Unit, Qt.QQmlEngine.newOverride(), engine => Qt.Action.pure(Unit, Unit{}))
    objects: U32 <- Qt.Runtime.liveObjects()
    connections: U32 <- Qt.Runtime.liveConnections()
    # The binding owns this application until process exit. Its borrowed
    # identity remains registered; the user-created parent has been destroyed.
    # The runtime-owned application is not a leakable handle.
    require(U32.is_eq(objects, 0) && U32.is_eq(connections, 0), "Unexpected resources after application guard checks")
    Qt.Action.lift(Unit, IO.print("QT612_HOST_LIFETIME_OK early_engines=1 reparent_rejected=1 destroy_rejected=1 deferred_rejected=1 release_safe=1 borrowed_host=1 connections=0"))

def checks() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    js: Result<&1, &1, U32 & String, Qt.QJSEngine> <- Qt.Action.attempt(Qt.QJSEngine, Qt.QJSEngine.new())
    rejected(Qt.QJSEngine, 6, js)
    qml: Result<&1, &1, U32 & String, Qt.QQmlEngine> <- Qt.Action.attempt(Qt.QQmlEngine, Qt.QQmlEngine.new_1(None{}))
    rejected(Qt.QQmlEngine, 6, qml)
    proxy: Result<&1, &1, U32 & String, Qt.QQmlEngine> <- Qt.Action.attempt(Qt.QQmlEngine, Qt.QQmlEngine.newOverride())
    rejected(Qt.QQmlEngine, 6, proxy)
    instance: Result<&1, &1, U32 & String, Qt.ObjectType.Instance(Engine())> <- Qt.Action.attempt(Qt.ObjectType.Instance(Engine()), Qt.QQmlEngine.newAs(~Engine()))
    rejected(Qt.ObjectType.Instance(Engine()), 6, instance)
    Qt.QCoreApplication.with(Unit, Qt.QCoreApplication.new(), application => demo())

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, checks()))
