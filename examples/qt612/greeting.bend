import Base
import ../../packages/qt612/qt.bend as Qt

def message() -> Qt.Property:
  Qt.Property.define("message", Qt.string())

def Greeting() -> Qt.ObjectType:
  Qt.QObject.define("Greeting", [message()])

def show(roots: List<&2, Qt.QObject>) -> Qt.Action(Unit):
  match roots:
    case Nil{}: Qt.Action.fail(Unit, 1, "Could not load Main.qml")
    case root <> rest:
      do Qt.Action<Unit>:
        code: Qt.Int32 <- Qt.QCoreApplication.exec()
        return Unit{}

def demo() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QGuiApplication <- Qt.QGuiApplication.new()
    +greeting: Qt.ObjectType.Instance(Greeting()) <- Qt.ObjectType.new(~Greeting())
    Qt.ObjectType.set(~Greeting(), ~message(), greeting, "Hello from Bend!")
    registration: Qt.Qml.Registration(Greeting()) <- Qt.Qml.registerSingletonInstance(~Greeting(), "Example", 1, 0, "Greeting", greeting)
    +engine: Qt.QQmlApplicationEngine <- Qt.QQmlApplicationEngine.new()
    Qt.QQmlApplicationEngine.load_2_String(engine, "Main.qml")
    roots: List<&2, Qt.QObject> <- Qt.QQmlApplicationEngine.rootObjects(engine)
    show(roots)

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, demo()))
