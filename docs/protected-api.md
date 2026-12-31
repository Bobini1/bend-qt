# Protected Qt members

Call protected members exposed by PySide through the same Bend class as
public members. For example, to insert a row at the start of a list model,
notify Qt before and after changing the model's data.

```bend
Qt.QAbstractListModel.beginInsertRows(model, parent, Qt.Int32{0}, Qt.Int32{0})
# Insert the row in the storage used by rowCount and data.
Qt.QAbstractListModel.endInsertRows(model)
```

For a top-level row, use an empty `QModelIndex` as `parent`.
[Complete list model](../scripts/fixtures/protected-members.bend)

- **Constructors.** `QCloseEvent.new_1(original)` copies an event. For an
  abstract class, use `newOverride` and install the [virtual handlers](embedding.md#handlers).
- **Enums.** `Qt.Property.define("viewState", Qt.QAbstractItemView.State.arg())`
  declares a property with Qt's `QAbstractItemView::State` metatype.
- **Proxy models.** For `QAbstractProxyModel.createSourceIndex`, pass the
  `ModelData` from `QModelIndex.internalPointer` on an index from the proxy's
  current source model. Bend rejects data from a different model.
- **Paint engines.** Treat handles from `QImage.paintEngine`,
  `QPainter.paintEngine` and `QPrinter.printEngine` as borrowed. Get a fresh
  handle after image detachment or a printer reset. `QPrinter.setEngines`
  keeps both supplied engines alive until the printer replaces or releases them.
