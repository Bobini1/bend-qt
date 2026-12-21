"""Explicitly constructed Qt application objects.

A program constructs its single application object as a C++ main does, with
QCoreApplication.new, QGuiApplication.new or QApplication.new, and runs it with
the bound static exec. Check application prerequisites before entering Qt
constructors and static functions that could abort the process.
"""
CORE, GUI, WIDGETS = 0, 1, 2
KINDS = {'QCoreApplication': CORE, 'QGuiApplication': GUI, 'QApplication': WIDGETS}
# Qt documents these for use before the application object exists.
BEFORE_APPLICATION_CLASSES = {'QSurfaceFormat'}
BEFORE_APPLICATION_FUNCTIONS = {('QtWebEngineQuick', 'initialize'), ('QtWebView', 'initialize'),
                                ('QQuick3D', 'idealSurfaceFormat')}


def emit(g):
    from module_partitions import exports_class
    for name, kind in KINDS.items():
        if name not in g.ids or not exports_class(g, name):
            continue
        operation = g.next_id
        g.next_id += 1
        g.cases.append(f'case {operation}: {{\n    return create_application(r, {kind}, {g.ids[name]});\n}}')
        g.emit_effect(name + '.new', [], {'kind': 'object', 'bend': name, 'raw': 'U32'}, operation,
                      doc='# Ownership: Scoped application handle. The runtime tears down the application at shutdown.')


def requirement(g, m):
    """The minimum application kind, or None for calls usable before startup."""
    f, owner = m['function'], m['class']
    if not (f['constructor'] or f['static']) or owner in KINDS or owner in BEFORE_APPLICATION_CLASSES:
        return None
    if (owner, f['name']) in BEFORE_APPLICATION_FUNCTIONS:
        return None
    # Static setters of global defaults, such as QQuickWindow.setGraphicsApi,
    # are meant to precede the application.
    if f['static'] and f['name'].startswith('set'):
        return None
    # A class needs the application its own module or a base class's module
    # requires: QQuickView through QWindow, QChart through QGraphicsWidget.
    # Module dependencies are too coarse: QSqlDatabase and QSignalSpy are
    # usable from a QCoreApplication program.
    packages, pending, seen = set(), [owner], set()
    while pending:
        name = pending.pop()
        if name in seen or name not in g.classes:
            continue
        seen.add(name)
        packages.add(g.classes[name].get('package'))
        pending.extend(g.classes[name].get('bases', []))
    if 'PySide6.QtWidgets' in packages:
        return WIDGETS
    if 'PySide6.QtGui' in packages:
        return GUI
    # QJSEngine's constructors call checkForApplicationInstance(), including
    # the protected constructor used by the QML engine hierarchy.
    if f['constructor'] and 'QJSEngine' in seen:
        return CORE
    return None


def guard_lines(g, m):
    kind = requirement(g, m)
    return [] if kind is None else [f'if (!bendqt::require_application(r, {kind})) return true;']
