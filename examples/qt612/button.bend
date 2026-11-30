import Base
import ../../packages/qt612/qt.bend as Qt

def clicked(checked: Bool) -> Qt.Action(Unit):
  Qt.QCoreApplication.quit()

def demo() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QApplication <- Qt.QApplication.new()
    +button: Qt.QPushButton <- Qt.QPushButton.new_1_String("Click to exit")
    connection: Qt.Connection <- Qt.Signal.connectStateless(~Qt.QPushButton.clicked(), ~clicked, button)
    Qt.QPushButton.show(button)
    code: Qt.Int32 <- Qt.QCoreApplication.exec()
    return Unit{}

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, demo()))
