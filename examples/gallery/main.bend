# Copyright (C) 2020 The Qt Company Ltd.
# SPDX-License-Identifier: BSD-3-Clause
# Widget Gallery, adapted from Qt 6.12.0's qtbase/examples/widgets/gallery.
import Base
import ../../packages/qt612/qt.bend as Qt
import ./controls.bend as Controls

def change_style(state: Unit, name: String) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    style: Qt.QStyle <- Qt.QApplication.setStyle__String(name)
    return Unit{}

def select_scheme(hints: Qt.QStyleHints, index: Qt.Int32) -> Qt.Action(Unit):
  Qt.QStyleHints.setColorScheme(hints, Qt.Qt.ColorScheme{Qt.Int32.word(index)})

def reflect_scheme(combo: Qt.QComboBox, scheme: Qt.Qt.ColorScheme) -> Qt.Action(Unit):
  Qt.QComboBox.setCurrentIndex(combo, Qt.Int32{Qt.Qt.ColorScheme.word(scheme)})

def appearance(+header: Qt.QHBoxLayout) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +grid: Qt.QGridLayout <- Qt.QGridLayout.new()
    Qt.QHBoxLayout.addLayout(header, Qt.QGridLayout.as_QLayout(grid), Qt.Int32{0})
    +styles: Qt.QComboBox <- Qt.QComboBox.new()
    names: List<&2, String> <- Qt.QStyleFactory.keys()
    Qt.QComboBox.addItems(styles, names)
    current: Qt.QStyle <- Qt.QApplication.style()
    name: String <- Qt.QStyle.objectName(current)
    index: Qt.Int32 <- Qt.QComboBox.findText__String_Qt_MatchFlag(styles, name, Qt.Qt.MatchFlag.MatchFixedString())
    Qt.QComboBox.setCurrentIndex(styles, index)
    style_connection: Qt.Connection <- Qt.Signal.connect(
      ~Qt.QComboBox.textActivated(), ~Unit, ~change_style, styles, Unit{})
    +style_label: Qt.QLabel <- Qt.QLabel.new__String("&Style:")
    Qt.QLabel.setBuddy(style_label, Qt.QComboBox.as_QWidget(styles))
    Controls.cell(grid, Qt.QLabel.as_QWidget(style_label), 0, 0, 1, 1)
    Controls.cell(grid, Qt.QComboBox.as_QWidget(styles), 0, 1, 1, 1)

    +schemes: Qt.QComboBox <- Qt.QComboBox.new()
    Qt.QComboBox.addItems(schemes, ["Auto", "Light", "Dark"])
    +hints: Qt.QStyleHints <- Qt.QGuiApplication.styleHints()
    current_scheme: Qt.Qt.ColorScheme <- Qt.QStyleHints.colorScheme(hints)
    reflect_scheme(schemes, current_scheme)
    select: Qt.Connection <- Qt.Signal.connect(
      ~Qt.QComboBox.currentIndexChanged(), ~Qt.QStyleHints, ~select_scheme, schemes, hints)
    reflect: Qt.Connection <- Qt.Signal.connect(
      ~Qt.QStyleHints.colorSchemeChanged(), ~Qt.QComboBox, ~reflect_scheme, hints, schemes)
    +scheme_label: Qt.QLabel <- Qt.QLabel.new__String("&Color Scheme:")
    Qt.QLabel.setBuddy(scheme_label, Qt.QComboBox.as_QWidget(schemes))
    Controls.cell(grid, Qt.QLabel.as_QWidget(scheme_label), 1, 0, 1, 1)
    Controls.cell(grid, Qt.QComboBox.as_QWidget(schemes), 1, 1, 1, 1)

def progress_tick(bar: Qt.QProgressBar) -> Qt.Action(Unit):
  +progress = bar
  do Qt.Action<Unit>:
    current: Qt.Int32 <- Qt.QProgressBar.value(progress)
    maximum: Qt.Int32 <- Qt.QProgressBar.maximum(progress)
    +value: U32 = Qt.Int32.word(current)
    step: U32 = U32.div(U32.sub(Qt.Int32.word(maximum), value), 100)
    Qt.QProgressBar.setValue(progress, Qt.Int32{U32.add(value, step)})

def progress_bar(dialog: Qt.QDialog) -> Qt.Action(Qt.QProgressBar):
  do Qt.Action<Qt.QProgressBar>:
    +bar: Qt.QProgressBar <- Qt.QProgressBar.new()
    Qt.QProgressBar.setRange(bar, Qt.Int32{0}, Qt.Int32{10000})
    Qt.QProgressBar.setValue(bar, Qt.Int32{0})
    +timer: Qt.QTimer <- Qt.QTimer.new__QObject(Qt.QDialog.as_QObject(dialog))
    connection: Qt.Connection <- Qt.Signal.connect(~Qt.QTimer.timeout(), ~Qt.QProgressBar, ~progress_tick, timer, bar)
    Qt.QTimer.start__Int32(timer, Qt.Int32{1000})
    return bar

def open_help(page: String) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    url: Qt.QUrl <- Qt.QUrl.new__String("https://doc.qt.io/qt-6/" ++ page ++ ".html")
    opened: Bool <- Qt.QDesktopServices.openUrl(url)
    return Unit{}

def module_help(state: Unit) -> Qt.Action(Unit):
  open_help("qtwidgets-index")

# Follow parents of internal widgets (for example a tree view's viewport)
# until we reach a widget that the gallery marked with its public Qt class.
def help_page(depth: Nat, +widget: Qt.QWidget) -> Qt.Action(String):
  match depth:
    case 0n: Qt.Action.pure(String, "qtwidgets-index")
    case 1n+remaining:
      Bool.pick(Qt.Action(String), U32.is_eq(Qt.QWidget.word(widget), 0),
        Qt.Action.pure(String, "qtwidgets-index"),
        do Qt.Action<String>:
          +name: String <- Qt.QWidget.toolTip(widget)
          page: String <- Bool.pick(Qt.Action(String), String.starts_with(name, "Q"),
            Qt.Action.pure(String, String.to_lower(name)),
            do Qt.Action<String>:
              parent: Qt.QWidget <- Qt.QWidget.parentWidget(widget)
              help_page(remaining, parent))
          return page)

def pointer_help(state: Unit) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    position: Qt.QPoint <- Qt.QCursor.pos()
    widget: Qt.QWidget <- Qt.QApplication.widgetAt__QPoint(position)
    page: String <- help_page(32n, widget)
    open_help(page)

def screen_info(+screen: Qt.QScreen) -> Qt.Action(String):
  do Qt.Action<String>:
    name: String <- Qt.QScreen.name(screen)
    +size: Qt.QSize <- Qt.QScreen.size(screen)
    width: Qt.Int32 <- Qt.QSize.width(size)
    height: Qt.Int32 <- Qt.QSize.height(size)
    dpi: Qt.F64 <- Qt.QScreen.logicalDotsPerInchX(screen)
    dpi_text: String <- Qt.F64.toString(dpi)
    ratio: Qt.F64 <- Qt.QScreen.devicePixelRatio(screen)
    ratio_text: String <- Qt.F64.toString(ratio)
    return name ++ "  " ++ U32.show(Qt.Int32.word(width)) ++ "×" ++ U32.show(Qt.Int32.word(height)) ++ "  " ++ dpi_text ++ " DPI, DPR=" ++ ratio_text

def screens_info(screens: List<&2, Qt.QScreen>, +current: Qt.QScreen) -> Qt.Action(String):
  match screens:
    case Nil{}: Qt.Action.pure(String, "")
    case Con{+screen, rest}:
      do Qt.Action<String>:
        line: String <- screen_info(screen)
        suffix: String <- screens_info(rest, current)
        marker: String = Bool.pick(String, U32.is_eq(Qt.QScreen.word(screen), Qt.QScreen.word(current)), " (current)", "")
        return line ++ marker ++ "\n" ++ suffix

def system_info(browser: Qt.QTextBrowser, current: Qt.QScreen) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    build: Maybe<&2, String> <- Qt.QLibraryInfo.build()
    os: String <- Qt.QSysInfo.prettyProductName()
    platform: String <- Qt.QGuiApplication.platformName()
    screens: List<&2, Qt.QScreen> <- Qt.QGuiApplication.screens()
    listing: String <- screens_info(screens, current)
    Qt.QTextBrowser.setPlainText(browser, "Build\n" ++ Maybe.default(&2, String, build, "Qt") ++
      "\n\nOperating system\n" ++ os ++ " / " ++ platform ++ "\n\nScreens\n" ++ listing)

def show_gallery() -> Qt.Action(Qt.QDialog):
  do Qt.Action<Qt.QDialog>:
    +dialog: Qt.QDialog <- Qt.QDialog.new()
    version: Qt.QVersionNumber <- Qt.QLibraryInfo.version()
    number: String <- Qt.QVersionNumber.toString(version)
    Qt.QDialog.setWindowTitle(dialog, "Widget Gallery Qt " ++ number)
    +layout: Qt.QVBoxLayout <- Qt.QVBoxLayout.new__QWidget(Qt.QDialog.as_QWidget(dialog))
    +header: Qt.QHBoxLayout <- Qt.QHBoxLayout.new()
    Qt.QVBoxLayout.addLayout(layout, Qt.QHBoxLayout.as_QLayout(header), Qt.Int32{0})
    appearance(header)
    Qt.QHBoxLayout.addStretch(header)
    key: Qt.QKeySequence <- Qt.QKeySequence.new__QKeySequence_StandardKey(Qt.QKeySequence.StandardKey.HelpContents())
    key_text: String <- Qt.QKeySequence.toString__QKeySequence_SequenceFormat(key, Qt.QKeySequence.SequenceFormat.NativeText())
    help: Qt.QLabel <- Qt.QLabel.new__String("Press <kbd>" ++ key_text ++ "</kbd> over a widget to see documentation")
    Qt.QHBoxLayout.addWidget__QWidget(header, Qt.QLabel.as_QWidget(help))
    Qt.QHBoxLayout.addStretch(header)
    +disable: Qt.QCheckBox <- Qt.QCheckBox.new__String("&Disable widgets")
    Qt.QCheckBox.setObjectName(disable, "disableWidgetsCheckBox")
    Qt.QHBoxLayout.addWidget__QWidget(header, Qt.QCheckBox.as_QWidget(disable))

    +panels: Qt.QWidget <- Qt.QWidget.new()
    Qt.QWidget.setObjectName(panels, "panels")
    +grid: Qt.QGridLayout <- Qt.QGridLayout.new__QWidget(panels)
    Qt.QVBoxLayout.addWidget__QWidget(layout, panels)
    buttons: Qt.QGroupBox <- Controls.buttons()
    inputs: Qt.QGroupBox <- Controls.inputs()
    tabs: Qt.QTabWidget <- Controls.item_views()
    +browser: Qt.QTextBrowser <- Qt.QTextBrowser.new()
    toolbox: Qt.QToolBox <- Controls.text_tools(browser)
    Controls.cell(grid, Qt.QGroupBox.as_QWidget(buttons), 0, 0, 1, 1)
    Controls.cell(grid, Qt.QGroupBox.as_QWidget(inputs), 0, 1, 1, 1)
    Controls.cell(grid, Qt.QTabWidget.as_QWidget(tabs), 1, 0, 1, 1)
    Controls.cell(grid, Qt.QToolBox.as_QWidget(toolbox), 1, 1, 1, 1)
    disable_connection: Qt.Connection <- Qt.Signal.connect(
      ~Qt.QCheckBox.toggled(), ~Qt.QWidget, ~Qt.QWidget.setDisabled, disable, panels)

    +progress: Qt.QProgressBar <- progress_bar(dialog)
    Qt.QProgressBar.setObjectName(progress, "progressBar")
    Qt.QVBoxLayout.addWidget__QWidget(layout, Qt.QProgressBar.as_QWidget(progress))
    actions: Qt.QDialogButtonBox.StandardButton = Qt.QDialogButtonBox.StandardButton.or(
      Qt.QDialogButtonBox.StandardButton.Help(), Qt.QDialogButtonBox.StandardButton.Close())
    +footer: Qt.QDialogButtonBox <- Qt.QDialogButtonBox.new__QDialogButtonBox_StandardButton(actions)
    Qt.QVBoxLayout.addWidget__QWidget(layout, Qt.QDialogButtonBox.as_QWidget(footer))
    close_connection: Qt.Connection <- Qt.Signal.connect(
      ~Qt.QDialogButtonBox.rejected(), ~Qt.QDialog, ~Qt.QDialog.reject, footer, dialog)
    help_connection: Qt.Connection <- Qt.Signal.connect(
      ~Qt.QDialogButtonBox.helpRequested(), ~Unit, ~module_help, footer, Unit{})
    shortcut: Qt.QShortcut <- Qt.QShortcut.new__QKeySequence_StandardKey_QObject(
      Qt.QKeySequence.StandardKey.HelpContents(), Qt.QDialog.as_QObject(dialog))
    shortcut_connection: Qt.Connection <- Qt.Signal.connect(~Qt.QShortcut.activated(), ~Unit, ~pointer_help, shortcut, Unit{})

    Qt.QDialog.resize__Int32_Int32(dialog, Qt.Int32{840}, Qt.Int32{680})
    Qt.QDialog.show(dialog)
    +window: Qt.QWindow <- Qt.QDialog.windowHandle(dialog)
    screen_connection: Qt.Connection <- Qt.Signal.connect(~Qt.QWindow.screenChanged(), ~Qt.QTextBrowser, ~system_info, window, browser)
    current: Qt.QScreen <- Qt.QDialog.screen(dialog)
    system_info(browser, current)
    return dialog

def run() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QApplication <- Qt.QApplication.new()
    dialog: Qt.QDialog <- show_gallery()
    code: Qt.Int32 <- Qt.QCoreApplication.exec()
    return Unit{}

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, run()))
