import Base
import ../../packages/qt612/qt.bend as Qt

def require(ok: Bool, message: String) -> Qt.Action(Unit):
  match ok:
    case True{}: Qt.Action.pure(Unit, Unit{})
    case False{}: Qt.Action.fail(Unit, 1, message)

def invalid(result: Result<&1, &1, U32 & String, Unit>) -> Qt.Action(Unit):
  match result:
    case Fail{(code, message)}: require(U32.is_eq(code, 22), message)
    case Done{unit}: Qt.Action.fail(Unit, 1, "Unsafe widget parenting succeeded")

def cleared(-A: Data, value: Maybe<&2, A>) -> Qt.Action(Unit):
  match value:
    case None{}: Qt.Action.pure(Unit, Unit{})
    case Some{object}: Qt.Action.fail(Unit, 1, "Setter did not clear the property")

def parenting() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +parent: Qt.QWidget <- Qt.QWidget.new()
    +button: Qt.QPushButton <- Qt.QPushButton.new()
    Qt.QPushButton.setParent_2_Maybe_QObject(button, Some{Qt.QWidget.as_QObject(parent)})
    window: Bool <- Qt.QPushButton.isWindow(button)
    require(Bool.not(window), "The button stayed a window after reparenting")
    other: Qt.QObject <- Qt.QObject.new()
    wrong: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QPushButton.setParent_2_Maybe_QObject(button, Some{other}))
    invalid(wrong)
    upcast: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.QObject.setParent(Qt.QPushButton.as_QObject(button), None{}))
    invalid(upcast)
    current: Qt.QWidget <- Qt.Action.requireSome(Qt.QWidget, Qt.QPushButton.parentWidget(button))
    require(U32.is_eq(Qt.QWidget.word(current), Qt.QWidget.word(parent)), "Rejected call changed the parent")
    Qt.QPushButton.setParent_2_Maybe_QObject(button, None{})
    detached: Bool <- Qt.QPushButton.isWindow(button)
    require(detached, "Detached button did not become a window")
    Qt.QPushButton.setParent_2_Maybe_QWidget(button, Some{parent})
    Qt.QPushButton.setParent_2_Maybe_QWidget(button, None{})

def resets() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +label: Qt.QLabel <- Qt.QLabel.new()
    +edit: Qt.QLineEdit <- Qt.QLineEdit.new()
    completer: Qt.QCompleter <- Qt.QCompleter.new()
    Qt.QLabel.setBuddy(label, Some{Qt.QLineEdit.as_QWidget(edit)})
    Qt.QLineEdit.setCompleter(edit, Some{completer})
    buddy: Qt.QWidget <- Qt.Action.requireSome(Qt.QWidget, Qt.QLabel.buddy(label))
    active: Qt.QCompleter <- Qt.Action.requireSome(Qt.QCompleter, Qt.QLineEdit.completer(edit))
    Qt.QLabel.setBuddy(label, None{})
    Qt.QLineEdit.setCompleter(edit, None{})
    after: Maybe<&2, Qt.QWidget> <- Qt.QLabel.buddy(label)
    cleared(Qt.QWidget, after)
    inactive: Maybe<&2, Qt.QCompleter> <- Qt.QLineEdit.completer(edit)
    cleared(Qt.QCompleter, inactive)

def checks() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QApplication <- Qt.QApplication.new()
    parenting()
    resets()

def main() -> IO(Unit):
  do IO<Unit>:
    IO.try(Unit, Qt.run(Unit, checks()))
    IO.print("QT612_WIDGET_PARENTING_OK")
