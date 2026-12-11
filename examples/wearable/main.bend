# Copyright (C) 2023 The Qt Company Ltd.
# SPDX-License-Identifier: BSD-3-Clause
import Base
import ../../packages/qt612/qt.bend as Qt

def require(ok: Bool, message: String) -> Qt.Action(Unit):
  match ok:
    case True{}: Qt.Action.pure(Unit, Unit{})
    case False{}: Qt.Action.fail(Unit, 1, message)

# Supply the two local data sets to QML before constructing the watch.
def load_data(context: Qt.QQmlContext, name: String, +path: String) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +file: Qt.QFile <- Qt.QFile.new__String(path)
    opened: Bool <- Qt.QFile.open__QIODeviceBase_OpenModeFlag(file, Qt.QIODeviceBase.OpenModeFlag.ReadOnly())
    require(opened, "Cannot open " ++ path)
    bytes: Qt.QByteArray <- Qt.QFile.readAll(file)
    parsed: Qt.Outputs_QJsonDocument_QJsonParseError <- Qt.QJsonDocument.fromJson(bytes)
    +document: Qt.QJsonDocument = Qt.Outputs_QJsonDocument_QJsonParseError.arg0(parsed)
    valid: Bool <- Qt.QJsonDocument.isObject(document)
    require(valid, "Expected a JSON object in " ++ path)
    data: Qt.QVariant <- Qt.QJsonDocument.toVariant(document)
    Qt.QQmlContext.setContextProperty__String_QVariant(context, name, data)
    return Unit{}

def run_window(roots: List<&2, Qt.QObject>) -> Qt.Action(Unit):
  match roots:
    case Nil{}: Qt.Action.fail(Unit, 1, "Could not load Wearable.Main")
    case _ <> _:
      do Qt.Action<Unit>:
        code: Qt.Int32 <- Qt.QCoreApplication.exec()
        return Unit{}

def watch() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QGuiApplication <- Qt.QGuiApplication.new()
    Qt.QCoreApplication.setApplicationName("Wearable")
    Qt.QCoreApplication.setOrganizationName("QtProject")
    Qt.QQuickStyle.setStyle("WearableStyle")
    Qt.Modules.Location.load()
    +engine: Qt.QQmlApplicationEngine <- Qt.QQmlApplicationEngine.new()
    +directory: String <- Qt.QCoreApplication.applicationDirPath()
    Qt.QQmlApplicationEngine.addImportPath(engine, directory)
    +context: Qt.QQmlContext <- Qt.QQmlApplicationEngine.rootContext(engine)
    Qt.scoped(Unit, load_data(context, "weatherSample", directory ++ "/Wearable/weather.json"))
    Qt.scoped(Unit, load_data(context, "offlineRoute", directory ++ "/Wearable/fallbackroute.json"))
    Qt.QQmlApplicationEngine.loadFromModule(engine, "Wearable", "Main")
    roots: List<&2, Qt.QObject> <- Qt.QQmlApplicationEngine.rootObjects(engine)
    run_window(roots)
    return Unit{}

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, watch()))
