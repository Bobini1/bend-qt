import Base
import ../../packages/qt612/qt.bend as Qt

def finished(message: String) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    Qt.Action.lift(Unit, IO.print(message))
    Qt.QCoreApplication.quit()

def demo() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QCoreApplication <- Qt.QCoreApplication.new()
    Qt.QTimer.singleShotWithHandler__Int32(~String, ~finished, Qt.Int32{250}, "Time is up.")
    code: Qt.Int32 <- Qt.QCoreApplication.exec()
    return Unit{}

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, demo()))
