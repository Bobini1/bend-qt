# Copyright (C) 2020 The Qt Company Ltd.
# SPDX-License-Identifier: BSD-3-Clause
# Ported from qtbase/examples/widgets/gallery/widgetgallery.cpp (Qt 6.12.0).
import Base
import ../../packages/qt612/qt.bend as Qt

# The tooltip doubles as the class name used by the gallery's Help shortcut.
def mark(+widget: Qt.QWidget) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    meta: Qt.QMetaObject <- Qt.QWidget.metaObject(widget)
    name: Maybe<&2, String> <- Qt.QMetaObject.className(meta)
    Qt.QWidget.setToolTip(widget, Maybe.default(&2, String, name, "QWidget"))

def stack(layout: Qt.QVBoxLayout, +widget: Qt.QWidget) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    mark(widget)
    Qt.QVBoxLayout.addWidget__QWidget(layout, widget)

def cell(layout: Qt.QGridLayout, +widget: Qt.QWidget, row: U32, column: U32,
         rows: U32, columns: U32) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    mark(widget)
    Qt.QGridLayout.addWidget__QWidget_Int32_Int32_Int32_Int32_Qt_AlignmentFlag(
      layout, widget, Qt.Int32{row}, Qt.Int32{column}, Qt.Int32{rows}, Qt.Int32{columns},
      Qt.Qt.AlignmentFlag{0})

def buttons() -> Qt.Action(Qt.QGroupBox):
  do Qt.Action<Qt.QGroupBox>:
    +group: Qt.QGroupBox <- Qt.QGroupBox.new__String("Buttons")
    +columns: Qt.QHBoxLayout <- Qt.QHBoxLayout.new__QWidget(Qt.QGroupBox.as_QWidget(group))
    +left: Qt.QVBoxLayout <- Qt.QVBoxLayout.new()
    +right: Qt.QVBoxLayout <- Qt.QVBoxLayout.new()
    Qt.QHBoxLayout.addLayout(columns, Qt.QVBoxLayout.as_QLayout(left), Qt.Int32{0})
    Qt.QHBoxLayout.addLayout(columns, Qt.QVBoxLayout.as_QLayout(right), Qt.Int32{0})

    +default_button: Qt.QPushButton <- Qt.QPushButton.new__String("Default Push Button")
    Qt.QPushButton.setDefault(default_button, True{})
    stack(left, Qt.QPushButton.as_QWidget(default_button))
    +toggle: Qt.QPushButton <- Qt.QPushButton.new__String("Toggle Push Button")
    Qt.QPushButton.setCheckable(toggle, True{})
    Qt.QPushButton.setChecked(toggle, True{})
    stack(left, Qt.QPushButton.as_QWidget(toggle))
    +flat: Qt.QPushButton <- Qt.QPushButton.new__String("Flat Push Button")
    Qt.QPushButton.setFlat(flat, True{})
    stack(left, Qt.QPushButton.as_QWidget(flat))

    +tools: Qt.QHBoxLayout <- Qt.QHBoxLayout.new()
    Qt.QVBoxLayout.addLayout(left, Qt.QHBoxLayout.as_QLayout(tools), Qt.Int32{0})
    +tool: Qt.QToolButton <- Qt.QToolButton.new()
    Qt.QToolButton.setText(tool, "Tool Button")
    mark(Qt.QToolButton.as_QWidget(tool))
    Qt.QHBoxLayout.addWidget__QWidget(tools, Qt.QToolButton.as_QWidget(tool))
    +popup: Qt.QToolButton <- Qt.QToolButton.new()
    Qt.QToolButton.setText(popup, "Menu Button")
    Qt.QToolButton.setPopupMode(popup, Qt.QToolButton.ToolButtonPopupMode.InstantPopup())
    +menu: Qt.QMenu <- Qt.QMenu.new__QWidget(Qt.QToolButton.as_QWidget(popup))
    option: Qt.QAction <- Qt.QMenu.addAction__String(menu, "Option")
    separator: Qt.QAction <- Qt.QMenu.addSeparator(menu)
    checkable: Qt.QAction <- Qt.QMenu.addAction__String(menu, "Checkable Option")
    Qt.QAction.setCheckable(checkable, True{})
    Qt.QToolButton.setMenu(popup, menu)
    mark(Qt.QToolButton.as_QWidget(popup))
    Qt.QHBoxLayout.addWidget__QWidget(tools, Qt.QToolButton.as_QWidget(popup))
    link: Qt.QCommandLinkButton <- Qt.QCommandLinkButton.new__String_String("Command Link Button", "Description")
    stack(left, Qt.QCommandLinkButton.as_QWidget(link))
    Qt.QVBoxLayout.addStretch(left)

    +first: Qt.QRadioButton <- Qt.QRadioButton.new__String("Radio button 1")
    Qt.QRadioButton.setChecked(first, True{})
    stack(right, Qt.QRadioButton.as_QWidget(first))
    second: Qt.QRadioButton <- Qt.QRadioButton.new__String("Radio button 2")
    stack(right, Qt.QRadioButton.as_QWidget(second))
    third: Qt.QRadioButton <- Qt.QRadioButton.new__String("Radio button 3")
    stack(right, Qt.QRadioButton.as_QWidget(third))
    +check: Qt.QCheckBox <- Qt.QCheckBox.new__String("Tri-state check box")
    Qt.QCheckBox.setTristate(check)
    Qt.QCheckBox.setCheckState(check, Qt.Qt.CheckState.PartiallyChecked())
    stack(right, Qt.QCheckBox.as_QWidget(check))
    Qt.QVBoxLayout.addStretch(right)
    return group

def inputs() -> Qt.Action(Qt.QGroupBox):
  do Qt.Action<Qt.QGroupBox>:
    +group: Qt.QGroupBox <- Qt.QGroupBox.new__String("Simple Input Widgets")
    Qt.QGroupBox.setCheckable(group, True{})
    +grid: Qt.QGridLayout <- Qt.QGridLayout.new__QWidget(Qt.QGroupBox.as_QWidget(group))
    +password: Qt.QLineEdit <- Qt.QLineEdit.new__String("s3cRe7")
    Qt.QLineEdit.setClearButtonEnabled(password, True{})
    Qt.QLineEdit.setEchoMode(password, Qt.QLineEdit.EchoMode.Password())
    cell(grid, Qt.QLineEdit.as_QWidget(password), 0, 0, 1, 2)
    +spin: Qt.QSpinBox <- Qt.QSpinBox.new()
    Qt.QSpinBox.setValue(spin, Qt.Int32{50})
    cell(grid, Qt.QSpinBox.as_QWidget(spin), 1, 0, 1, 2)
    now: Qt.QDateTime <- Qt.QDateTime.currentDateTime()
    date: Qt.QDateTimeEdit <- Qt.QDateTimeEdit.new__QDateTime(now)
    cell(grid, Qt.QDateTimeEdit.as_QWidget(date), 2, 0, 1, 2)
    +slider: Qt.QSlider <- Qt.QSlider.new__Qt_Orientation(Qt.Qt.Orientation.Horizontal())
    Qt.QSlider.setValue(slider, Qt.Int32{40})
    cell(grid, Qt.QSlider.as_QWidget(slider), 3, 0, 1, 1)
    +scroll: Qt.QScrollBar <- Qt.QScrollBar.new__Qt_Orientation(Qt.Qt.Orientation.Horizontal())
    Qt.QScrollBar.setValue(scroll, Qt.Int32{60})
    cell(grid, Qt.QScrollBar.as_QWidget(scroll), 4, 0, 1, 1)
    +dial: Qt.QDial <- Qt.QDial.new()
    Qt.QDial.setNotchesVisible(dial, True{})
    Qt.QDial.setValue(dial, Qt.Int32{30})
    cell(grid, Qt.QDial.as_QWidget(dial), 3, 1, 2, 1)
    Qt.QGridLayout.setRowStretch(grid, Qt.Int32{5}, Qt.Int32{1})
    return group

def model_item(model: Qt.QStandardItemModel, pixmap: Qt.QStyle.StandardPixmap,
               title: String) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    style: Qt.QStyle <- Qt.QApplication.style()
    icon: Qt.QIcon <- Qt.QStyle.standardIcon__QStyle_StandardPixmap(style, pixmap)
    item: Qt.QStandardItem <- Qt.QStandardItem.new__QIcon_String(icon, title)
    Qt.QStandardItemModel.appendRow__QStandardItem(model, item)

def item_views() -> Qt.Action(Qt.QTabWidget):
  do Qt.Action<Qt.QTabWidget>:
    +tabs: Qt.QTabWidget <- Qt.QTabWidget.new()
    Qt.QTabWidget.setSizePolicy__QSizePolicy_Policy_QSizePolicy_Policy(tabs,
      Qt.QSizePolicy.Policy.Preferred(), Qt.QSizePolicy.Policy.Ignored())
    +tree: Qt.QTreeView <- Qt.QTreeView.new()
    +files: Qt.QFileSystemModel <- Qt.QFileSystemModel.new__QObject(Qt.QTreeView.as_QObject(tree))
    root: String <- Qt.QDir.rootPath()
    root_index: Qt.QModelIndex <- Qt.QFileSystemModel.setRootPath(files, root)
    Qt.QTreeView.setModel(tree, Qt.QFileSystemModel.as_QAbstractItemModel(files))
    mark(Qt.QTreeView.as_QWidget(tree))
    tree_page: Qt.Int32 <- Qt.QTabWidget.addTab__QWidget_String(tabs, Qt.QTreeView.as_QWidget(tree), "&Tree View")
    +table: Qt.QTableWidget <- Qt.QTableWidget.new__Int32_Int32(Qt.Int32{10}, Qt.Int32{10})
    mark(Qt.QTableWidget.as_QWidget(table))
    table_page: Qt.Int32 <- Qt.QTabWidget.addTab__QWidget_String(tabs, Qt.QTableWidget.as_QWidget(table), "T&able")

    +model: Qt.QStandardItemModel <- Qt.QStandardItemModel.new__QObject(Qt.QTabWidget.as_QObject(tabs))
    model_item(model, Qt.QStyle.StandardPixmap.SP_DirOpenIcon(), "Directory")
    model_item(model, Qt.QStyle.StandardPixmap.SP_ComputerIcon(), "Computer")
    +list: Qt.QListView <- Qt.QListView.new()
    Qt.QListView.setModel(list, Qt.QStandardItemModel.as_QAbstractItemModel(model))
    mark(Qt.QListView.as_QWidget(list))
    list_page: Qt.Int32 <- Qt.QTabWidget.addTab__QWidget_String(tabs, Qt.QListView.as_QWidget(list), "&List")
    +icons: Qt.QListView <- Qt.QListView.new()
    Qt.QListView.setViewMode(icons, Qt.QListView.ViewMode.IconMode())
    Qt.QListView.setModel(icons, Qt.QStandardItemModel.as_QAbstractItemModel(model))
    mark(Qt.QListView.as_QWidget(icons))
    icons_page: Qt.Int32 <- Qt.QTabWidget.addTab__QWidget_String(tabs, Qt.QListView.as_QWidget(icons), "&Icon Mode List")
    return tabs

def poem() -> List<&2, String>:
  ["Twinkle, twinkle, little star,",
   "How I wonder what you are.",
   "Up above the world so high,",
   "Like a diamond in the sky.",
   "Twinkle, twinkle, little star,",
   "How I wonder what you are!"]

def text_tools(+browser: Qt.QTextBrowser) -> Qt.Action(Qt.QToolBox):
  do Qt.Action<Qt.QToolBox>:
    +box: Qt.QToolBox <- Qt.QToolBox.new()
    +rich: Qt.QTextEdit <- Qt.QTextEdit.new()
    Qt.QTextEdit.setHtml(rich, "<center><i>" ++ String.join(poem(), "<br>") ++ "</i></center>")
    mark(Qt.QTextEdit.as_QWidget(rich))
    rich_page: Qt.Int32 <- Qt.QToolBox.addItem__QWidget_String(box, Qt.QTextEdit.as_QWidget(rich), "Text Edit")
    +plain: Qt.QPlainTextEdit <- Qt.QPlainTextEdit.new__String(String.join(poem(), "\n"))
    mark(Qt.QPlainTextEdit.as_QWidget(plain))
    plain_page: Qt.Int32 <- Qt.QToolBox.addItem__QWidget_String(box, Qt.QPlainTextEdit.as_QWidget(plain), "Plain Text Edit")
    mark(Qt.QTextBrowser.as_QWidget(browser))
    info_page: Qt.Int32 <- Qt.QToolBox.addItem__QWidget_String(box, Qt.QTextBrowser.as_QWidget(browser), "Text Browser")
    return box
