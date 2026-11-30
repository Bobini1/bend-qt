import Base
import ../../packages/qt612/qt.bend as Qt

def require(ok: Bool, message: String) -> Qt.Action(Unit):
  match ok:
    case True{}: Qt.Action.pure(Unit, Unit{})
    case False{}: Qt.Action.fail(Unit, 1, message)

def absent(value: Maybe<&2, Qt.QObject>) -> Qt.Action(Unit):
  match value:
    case None{}: Qt.Action.pure(Unit, Unit{})
    case Some{object}: Qt.Action.fail(Unit, 1, "Expected a parentless object")

def failed(result: Result<&1, &1, U32 & String, Unit>, code: U32) -> Qt.Action(Unit):
  match result:
    case Fail{(actual, message)}: require(U32.is_eq(actual, code), message)
    case Done{unit}: Qt.Action.fail(Unit, 1, "Invalid pointer argument was accepted")

def parents(+parent: Qt.QObject, +child: Qt.QObject) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    initial: Maybe<&2, Qt.QObject> <- Qt.QObject.parent(child)
    absent(initial)
    Qt.QObject.setParent(child, Some{parent})
    attached: Qt.QObject <- Qt.Action.requireSome(Qt.QObject, Qt.QObject.parent(child))
    Qt.QObject.setObjectName(attached, "parent")
    name: String <- Qt.QObject.objectName(parent)
    require(String.eq(name, "parent"), "Parent identity changed")
    bad: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QObject.setParent(child, Some{Qt.QObject{0}}))
    failed(bad, 22)
    Qt.QObject.setParent(child, None{})
    detached: Maybe<&2, Qt.QObject> <- Qt.QObject.parent(child)
    absent(detached)
    +expired: Qt.QObject <- Qt.QObject.new()
    Qt.QObject.destroy(expired)
    stale: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QObject.setParent(child, Some{expired}))
    failed(stale, 116)
    required: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QObject.installEventFilter(child, Qt.QObject{0}))
    failed(required, 22)

def main() -> IO(Unit):
  do IO<Unit>:
    IO.try(Unit, Qt.run(Unit, Qt.QCoreApplication.with(Unit, Qt.QCoreApplication.new(), app =>
      Qt.QObject.with(Unit, Qt.QObject.new(), parent =>
        Qt.QObject.with(Unit, Qt.QObject.new(), child => parents(parent, child))))))
    IO.print("QT612_POINTER_NULLABILITY_OK")
