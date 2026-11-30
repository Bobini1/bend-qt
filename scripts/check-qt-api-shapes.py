#!/usr/bin/env python3
"""Check the generated public Qt declarations using a single streaming pass."""
import argparse
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]

# A unique shortest call can use the bare name. Other overloaded calls count the receiver.
# Shiboken's unnamed QWidget parameter legitimately falls back to arg0.
DECLARATIONS = (
    'def QObject.setObjectName(self: QObject, name: String) -> Action(Unit):',
    'def QObject.setParent(self: QObject, parent: Maybe<&2, QObject>) -> Action(Unit):',
    'def QLabel.setNum_2_F64(self: QLabel, +arg0: F64) -> Action(Unit):',
    'def QLabel.setNum_2_Int32(self: QLabel, arg0: Int32) -> Action(Unit):',
    'def QListWidgetItem.new() -> Action(QListWidgetItem):',
    'def QNetworkRequest.setHeader(self: QNetworkRequest, header: QNetworkRequest.KnownHeaders, value: QVariant) -> Action(Unit):',
    'def QGridLayout.addWidget(self: QGridLayout, w: QWidget) -> Action(Unit):',
    'def QGridLayout.addWidget_5(self: QGridLayout, arg0: QWidget, row: Int32, column: Int32, alignment: Qt.AlignmentFlag) -> Action(Unit):',
    'def QGridLayout.addWidget_4(self: QGridLayout, arg0: QWidget, row: Int32, column: Int32) -> Action(Unit):',
    'def QListWidgetItem.new_3_String(text: String, listview: Maybe<&2, QListWidget>, type_: Int32) -> Action(QListWidgetItem):',
    'def QListWidgetItem.new_2_String(text: String, listview: Maybe<&2, QListWidget>) -> Action(QListWidgetItem):',
    'def QValidator.fixup(self: QValidator, arg0: String) -> Action(String):',
    'def QOpenGLFunctions.glGetShaderiv(self: QOpenGLFunctions, shader: U32, pname: U32) -> Action(Int32):',
    'def QPixmap.scroll(self: QPixmap, dx: Int32, dy: Int32, rect: QRect) -> Action(QRegion):',
    'def QItemSelection.swap(self: QItemSelection, other: List<&2, QItemSelectionRange>) -> Action(List<&2, QItemSelectionRange>):',
    'def QItemSelection.swap.withResult(-A: Type, acquire: Action(List<&2, QItemSelectionRange>), body: List<&2, QItemSelectionRange> -> Action(A)) -> Action(A):',
    'def QColor.getRgb(self: QColor) -> Action(QColor.getRgb.Result):',
    '  QColor.getRgb.Result{r: Int32, g: Int32, b: Int32, a: Int32}',
    'def QAccessibleTextInterface.attributes(self: QAccessibleTextInterface, offset: Int32) -> Action(QAccessibleTextInterface.attributes.Result):',
    '  QAccessibleTextInterface.attributes.Result{result: String, startOffset: Int32, endOffset: Int32}',
    'def QCborValue.fromCbor_1_QByteArray.Result.with(-A: Type, acquire: Action(QCborValue.fromCbor_1_QByteArray.Result), body: QCborValue.fromCbor_1_QByteArray.Result -> Action(A)) -> Action(A):',
    'def QDBusAbstractInterface.callWithArgumentList(self: QDBusAbstractInterface, mode: QDBus.CallMode, method: String, args: List<&2, QVariant>) -> Action(QDBusMessage):',
    'def QObject.Virtual.event.handle(~S: Data, ~f: S -> QEvent -> Action(Bool), self: QObject, state: S) -> Action(Unit):',
    'def QIODevice.Virtual.readData.handle(~S: Data, ~f: S -> Int64 -> Action(CallbackReply_Int64_QByteArray), self: QIODevice, state: S) -> Action(Unit):',
    'def QTimer.singleShotWithHandler(~S: Data, ~f: S -> Action(Unit), msec: Int32, state: S) -> Action(Unit):',
)

# Check the placement of raw transport without pinning its private wire types.
INTERNAL = {
    'Internal.HandlerRequest', 'Internal.Handler.answer', 'Internal.Handler.malformed',
    'Internal.Signal.invoke', 'Internal.Method.invoke', 'Internal.QObject.Virtual.event.invoke',
    'Internal.QTimer.Handler.singleShot.invoke',
}
FORBIDDEN = re.compile(
    r'(?:QDBus(?:AbstractInterface|ConnectionInterface|Interface)\.internalConstCall(?:_.*)?'
    r'|QLabel\.setNum(?:__.*)?|QGridLayout\.addWidget(?:_2|__.*)|QListWidgetItem\.new(?:_0|__.*)'
    r'|QMenuBar\.setCornerWidget'  # The old bare name belongs to the full native declaration.
    r'|(?:Outputs_|CallbackArgs_).*|HandlerRequest(?:\..*)?|Handler\.(?:answer|malformed)'
    r'|(?:Signal|Method)\.invoke(?:_.*)?|.*\.(?:Virtual|Handler)\..*\.(?:run|apply|invoke))'
)
NAME = re.compile(r'^(?:def|type) ([\w.]+)')
UNPARENTED_TEXT_ITEM = re.compile(r'^def QListWidgetItem\.new(?:_\w+)?\(\+?\w+: String\)')


def check(lines):
    missing = set(DECLARATIONS)
    internal = INTERNAL.copy()
    forbidden = set()
    for line in lines:
        missing.discard(line.rstrip('\n'))
        if not line.startswith(('def ', 'type ')):
            continue
        match = NAME.match(line)
        if match:
            name = match[1]
            internal.discard(name)
            if UNPARENTED_TEXT_ITEM.match(line):
                forbidden.add(name)
            if not name.startswith('Internal.') and FORBIDDEN.fullmatch(name):
                forbidden.add(name)
    errors = [f'Missing declaration: {line}' for line in sorted(missing)]
    errors.extend(f'Missing internal callback definition: {name}' for name in sorted(internal))
    errors.extend(f'Unexpected public declaration: {name}' for name in sorted(forbidden))
    if errors:
        raise ValueError('\n'.join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=ROOT / 'packages/qt612')
    args = parser.parse_args()
    with (args.package / 'qt.bend').open() as source:
        check(source)
    print('PASS Qt API declarations, ownership scopes, default overloads and callback boundaries')


if __name__ == '__main__':
    main()
