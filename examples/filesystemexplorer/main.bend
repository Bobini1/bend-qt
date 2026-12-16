# Copyright (C) 2023 The Qt Company Ltd.
# SPDX-License-Identifier: BSD-3-Clause
import Base
import ../../packages/qt612/qt.bend as Qt
import ./backend.bend as Explorer

def directory_path(info: Qt.QFileInfo, valid: Bool) -> Qt.Action(String):
  match valid:
    case True{}: Qt.QFileInfo.absoluteFilePath(info)
    case False{}: Qt.Action.fail(String, 2, "The initial path must be a directory")

def initial_directory(path: Maybe<String>) -> Qt.Action(String):
  match path:
    case None{}: Qt.QDir.homePath()
    case Some{name}:
      do Qt.Action<String>:
        +info: Qt.QFileInfo <- Qt.QFileInfo.new_1_String(name)
        valid: Bool <- Qt.QFileInfo.isDir(info)
        directory_path(info, valid)

def exit_status(+code: U32) -> Qt.Action(Unit):
  match code:
    case 0: Qt.Action.pure(Unit, Unit{})
    case _: Qt.Action.fail(Unit, code, "Qt exited with status " ++ U32.show(code))

def run_window(roots: List<&2, Qt.QObject>) -> Qt.Action(Unit):
  match roots:
    case Nil{}: Qt.Action.fail(Unit, 1, "Could not load FileSystemModule/Main.qml beside the executable")
    case root <> rest:
      do Qt.Action<Unit>:
        status: Qt.Int32 <- Qt.QCoreApplication.exec()
        exit_status(Qt.Int32.word(status))

def load(+engine: Qt.QQmlApplicationEngine, +files: Qt.QFileSystemModel,
        lines: Qt.QStringListModel, backend: Qt.ObjectType.Instance(Explorer.Backend()),
        root_index: Qt.QModelIndex) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +qml: Qt.QQmlEngine = Qt.QQmlApplicationEngine.as_QQmlEngine(engine)
    +context: Qt.QQmlContext <- Qt.Action.requireSome(Qt.QQmlContext, Qt.QQmlEngine.rootContext(qml))
    index: Qt.QVariant <- Qt.QVariant.from_QModelIndex(root_index)
    Qt.QQmlContext.setContextProperty_3_QVariant(context, "initialRootIndex", index)
    Qt.QQmlContext.setContextProperty_3_Maybe_QObject(context, "fileSystemModel", Some{Qt.QFileSystemModel.as_QObject(files)})
    Qt.QQmlContext.setContextProperty_3_Maybe_QObject(context, "lineNumbersModel", Some{Qt.QStringListModel.as_QObject(lines)})
    Qt.QQmlContext.setContextProperty_3_Maybe_QObject(context, "explorer", Some{Qt.ObjectType.as_QObject(~Explorer.Backend(), backend)})
    +directory: String <- Qt.QCoreApplication.applicationDirPath()
    Qt.QIcon.with(Unit, Qt.QIcon.new_1_String(directory ++ "/FileSystemModule/icons/app_icon.svg"), Qt.QGuiApplication.setWindowIcon)
    Qt.QQmlEngine.addImportPath(qml, directory)
    Qt.QQmlApplicationEngine.loadFromModule(engine, "FileSystemModule", "Main")
    roots: List<&2, Qt.QObject> <- Qt.QQmlApplicationEngine.rootObjects(engine)
    run_window(roots)

def start(initial: Maybe<String>) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QApplication <- Qt.QApplication.new()
    Qt.QCoreApplication.setOrganizationName("QtProject")
    Qt.QCoreApplication.setApplicationName("File System Explorer")
    path: String <- initial_directory(initial)
    +files: Qt.QFileSystemModel <- Qt.QFileSystemModel.new()
    filter: Qt.QDir.Filter = Qt.QDir.Filter.or(Qt.QDir.Filter.AllEntries(),
      Qt.QDir.Filter.or(Qt.QDir.Filter.Hidden(), Qt.QDir.Filter.NoDotAndDotDot()))
    Qt.QFileSystemModel.setFilter(files, filter)
    root_index: Qt.QModelIndex <- Qt.QFileSystemModel.setRootPath(files, path)
    +lines: Qt.QStringListModel <- Qt.QStringListModel.new()
    database: Qt.QMimeDatabase <- Qt.QMimeDatabase.new()
    +backend: Qt.ObjectType.Instance(Explorer.Backend()) <- Qt.ObjectType.new(~Explorer.Backend())
    Explorer.attach(backend, database, lines)
    Qt.QQmlApplicationEngine.with(Unit, Qt.QQmlApplicationEngine.new(),
      engine => load(engine, files, lines, backend, root_index))

def argument(value: String, help: Bool, version: Bool) -> IO(Unit):
  match help version:
    case True{} _: IO.print("Usage: filesystemexplorer [directory]")
    case False{} True{}: IO.print("File System Explorer for Qt 6.12.0")
    case False{} False{}: IO.try(Unit, Qt.run(Unit, start(Some{value})))

def launch(args: List<String>) -> IO(Unit):
  match args:
    case program <> Nil{}: IO.try(Unit, Qt.run(Unit, start(None{})))
    case program <> +path <> Nil{}:
      argument(path, String.eq(path, "--help") || String.eq(path, "-h"),
        String.eq(path, "--version") || String.eq(path, "-v"))
    case _: IO.die(Unit, 2, "Usage: filesystemexplorer [directory]")

def main() -> IO(Unit):
  do IO<Unit>:
    args: List<String> <- IO.args()
    launch(args)
