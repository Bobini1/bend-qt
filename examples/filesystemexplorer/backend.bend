# Copyright (C) 2023 The Qt Company Ltd.
# SPDX-License-Identifier: BSD-3-Clause
# Bend port of filesystemmodel.cpp and linenumbermodel.cpp.
import Base
import ../../packages/qt612/qt.bend as Qt

def read_method() -> Qt.Method:
  Qt.Method.define("readFile", [Qt.string()], Qt.string())

def line_method() -> Qt.Method:
  Qt.Method.define("currentLineNumber", [Qt.QQuickTextDocument.arg(), Qt.int32()], Qt.int32())

def resize_method() -> Qt.Method:
  Qt.Method.define("setLineCount", [Qt.int32()], Qt.unit())

def Backend() -> Qt.ObjectType:
  Qt.ObjectType.withMethods(Qt.QObject.define("ExplorerBackend", []),
    [read_method(), line_method(), resize_method()])

def too_large() -> Qt.Action(String):
  Qt.Action.pure(String, "File size is too big.\nYou can read files up to 2 MB.")

def decode(bytes: Qt.QByteArray, large: Bool) -> Qt.Action(String):
  match large:
    case True{}: too_large()
    case False{}:
      Qt.QTextStream.with(String,
        Qt.QTextStream.new__QByteArray_QIODeviceBase_OpenModeFlag(bytes, Qt.QIODeviceBase.OpenModeFlag.ReadOnly()),
        Qt.QTextStream.readAll)

def read_open_file(file: Qt.QFile, opened: Bool) -> Qt.Action(String):
  match opened:
    case False{}: Qt.Action.pure(String, "Error opening the file.")
    case True{}:
      do Qt.Action<String>:
        +bytes: Qt.QByteArray <- Qt.QIODevice.read__Int64(Qt.QFile.as_QIODevice(file), Qt.Int64{2000000, 0})
        size: Qt.Int64 <- Qt.QByteArray.size(bytes)
        decode(bytes, U32.is_ge(Qt.Int64.lo(size), 2000000))

def read_text(path: String, supported: Bool) -> Qt.Action(String):
  match supported:
    case False{}: Qt.Action.pure(String, "File type not supported.")
    case True{}:
      do Qt.Action<String>:
        +file: Qt.QFile <- Qt.QFile.new__String(path)
        mode: Qt.QIODeviceBase.OpenModeFlag = Qt.QIODeviceBase.OpenModeFlag.or(
          Qt.QIODeviceBase.OpenModeFlag.ReadOnly(), Qt.QIODeviceBase.OpenModeFlag.Text())
        opened: Bool <- Qt.QFile.open__QIODeviceBase_OpenModeFlag(file, mode)
        read_open_file(file, opened)

def read_regular(db: Qt.QMimeDatabase, +path: String, regular: Bool, large: Bool) -> Qt.Action(String):
  match regular large:
    case False{} _: Qt.Action.pure(String, "Select a regular file.")
    case True{} True{}: too_large()
    case True{} False{}:
      do Qt.Action<String>:
        mime: Qt.QMimeType <- Qt.QMimeDatabase.mimeTypeForFile__String(db, path)
        supported: Bool <- Qt.QMimeType.inherits(mime, "text/plain")
        read_text(path, supported)

def read_path(db: Qt.QMimeDatabase, +path: String, empty: Bool) -> Qt.Action(String):
  match empty:
    case True{}: Qt.Action.pure(String, "")
    case False{}:
      do Qt.Action<String>:
        +info: Qt.QFileInfo <- Qt.QFileInfo.new__String(path)
        regular: Bool <- Qt.QFileInfo.isFile(info)
        +size: Qt.Int64 <- Qt.QFileInfo.size(info)
        large: Bool = U32.is_ne(Qt.Int64.hi(size), 0) || U32.is_ge(Qt.Int64.lo(size), 2000000)
        read_regular(db, path, regular, large)

def read_file(db: Qt.QMimeDatabase, path: String) -> Qt.Action(String):
  +name = path
  Qt.scoped(String, read_path(db, name, String.eq(name, "")))

def current_line(state: Unit, quick: Qt.QQuickTextDocument, cursor: Qt.Int32) -> Qt.Action(Qt.Int32):
  do Qt.Action<Qt.Int32>:
    doc: Qt.QTextDocument <- Qt.QQuickTextDocument.textDocument(quick)
    Qt.QTextBlock.with(Qt.Int32, Qt.QTextDocument.findBlock(doc, cursor), Qt.QTextBlock.blockNumber)

def check_rows(changed: Bool) -> Qt.Action(Unit):
  match changed:
    case True{}: Qt.Action.pure(Unit, Unit{})
    case False{}: Qt.Action.fail(Unit, 1, "Could not resize the line number model")

def resize(lines: Qt.QStringListModel, +old: U32, +count: U32, grows: Bool, shrinks: Bool) -> Qt.Action(Unit):
  match grows shrinks:
    case True{} _:
      do Qt.Action<Unit>:
        ok: Bool <- Qt.QStringListModel.insertRows__Int32_Int32(lines, Qt.Int32{old}, Qt.Int32{(count - old : U32)})
        check_rows(ok)
    case False{} True{}:
      do Qt.Action<Unit>:
        parent: Qt.QModelIndex <- Qt.QModelIndex.new()
        ok: Bool <- Qt.QStringListModel.removeRows(lines, Qt.Int32{count}, Qt.Int32{(old - count : U32)}, parent)
        check_rows(ok)
    case False{} False{}: Qt.Action.pure(Unit, Unit{})

def resize_valid(+lines: Qt.QStringListModel, +count: U32, negative: Bool) -> Qt.Action(Unit):
  match negative:
    case True{}: Qt.Action.fail(Unit, 22, "Line count must be nonnegative")
    case False{}:
      do Qt.Action<Unit>:
        previous: Qt.Int32 <- Qt.QStringListModel.rowCount(lines)
        +old: U32 = Qt.Int32.word(previous)
        resize(lines, old, count, U32.is_lt(old, count), U32.is_gt(old, count))

def set_line_count(lines: Qt.QStringListModel, count: Qt.Int32) -> Qt.Action(Unit):
  +size = Qt.Int32.word(count)
  resize_valid(lines, size, U32.is_ge(size, 2147483648))

def attach(+backend: Qt.ObjectType.Instance(Backend()), db: Qt.QMimeDatabase, lines: Qt.QStringListModel) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    Qt.ObjectType.handle(~Backend(), ~read_method(), ~Qt.QMimeDatabase, ~read_file, backend, db)
    Qt.ObjectType.handle(~Backend(), ~line_method(), ~Unit, ~current_line, backend, Unit{})
    Qt.ObjectType.handle(~Backend(), ~resize_method(), ~Qt.QStringListModel, ~set_line_count, backend, lines)
