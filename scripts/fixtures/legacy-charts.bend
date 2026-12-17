import Base
import ../../packages/qt612/qt.bend as Qt

def require(ok: Bool, message: String) -> Qt.Action(Unit):
  match ok:
    case True{}: Qt.Action.pure(Unit, Unit{})
    case False{}: Qt.Action.fail(Unit, 1, message)

def count_changed(probe: Qt.QObject, count: Qt.Int32) -> Qt.Action(Unit):
  Qt.QObject.setObjectName(probe, U32.show(Qt.Int32.word(count)))

def series_count(series: Qt.Charts.QLineSeries, values: List<&2, Qt.Charts.QAbstractSeries>) -> Qt.Action(Unit):
  match values:
    case value <> Nil{}: require(U32.is_eq(Qt.Charts.QAbstractSeries.word(value), Qt.Charts.QLineSeries.word(series)), "Chart changed series identity")
    case _: Qt.Action.fail(Unit, 1, "Chart has the wrong series count")

def scatter_snapshot(values: List<&2, Qt.DataVisualization.QScatterDataItem>) -> Qt.Action(Unit):
  match values:
    case value <> rest: do Qt.Action<Unit>:
      position: Qt.QVector3D <- Qt.DataVisualization.QScatterDataItem.position(value)
      return Unit{}
    case _: Qt.Action.fail(Unit, 1, "Scatter snapshot was empty")

def surface_snapshot(values: List<&2, List<&2, Qt.DataVisualization.QSurfaceDataItem>>) -> Qt.Action(Unit):
  match values:
    case (item <> Nil{}) <> rest: do Qt.Action<Unit>:
      position: Qt.QVector3D <- Qt.DataVisualization.QSurfaceDataItem.position(item)
      return Unit{}
    case _: Qt.Action.fail(Unit, 1, "Surface array snapshot had the wrong shape")

def charts() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +chart: Qt.Charts.QChart <- Qt.Charts.QChart.new()
    +series: Qt.Charts.QLineSeries <- Qt.Charts.QLineSeries.new()
    +probe: Qt.QObject <- Qt.QObject.new()
    connection: Qt.Connection <- Qt.Signal.connect(~Qt.Charts.QLineSeries.pointAdded(), ~Qt.QObject, ~count_changed, series, probe)
    Qt.Charts.QXYSeries.append_3(Qt.Charts.QLineSeries.as_QXYSeries(series), Qt.F64{0, 0}, Qt.F64{0, 1072693248})
    Qt.Charts.QXYSeries.append_3(Qt.Charts.QLineSeries.as_QXYSeries(series), Qt.F64{0, 1072693248}, Qt.F64{0, 1073741824})
    count: Qt.Int32 <- Qt.Charts.QXYSeries.count(Qt.Charts.QLineSeries.as_QXYSeries(series))
    require(U32.is_eq(Qt.Int32.word(count), 2), "Chart points were not appended")
    seen: String <- Qt.QObject.objectName(probe)
    require(String.eq(seen, "1"), "Chart signal did not reach Bend synchronously")
    Qt.Charts.QChart.addSeries(chart, Qt.Charts.QLineSeries.as_QAbstractSeries(series))
    Qt.Charts.QChart.createDefaultAxes(chart)
    values: List<&2, Qt.Charts.QAbstractSeries> <- Qt.Charts.QChart.series(chart)
    series_count(series, values)

def scatter() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +proxy: Qt.DataVisualization.QScatterDataProxy <- Qt.DataVisualization.QScatterDataProxy.new()
    +probe: Qt.QObject <- Qt.QObject.new()
    connection: Qt.Connection <- Qt.Signal.connect(~Qt.DataVisualization.QScatterDataProxy.itemCountChanged(), ~Qt.QObject, ~count_changed, proxy, probe)
    +position: Qt.QVector3D <- Qt.QVector3D.new()
    +item: Qt.DataVisualization.QScatterDataItem <- Qt.DataVisualization.QScatterDataItem.new_1_QVector3D(position)
    index: Qt.Int32 <- Qt.DataVisualization.QScatterDataProxy.addItem(proxy, item)
    require(U32.is_eq(Qt.Int32.word(index), 0), "Scatter insertion index changed")
    Qt.DataVisualization.QScatterDataProxy.resetArray(proxy, [item, item])
    Qt.DataVisualization.QScatterDataItem.release(item)
    count: Qt.Int32 <- Qt.DataVisualization.QScatterDataProxy.itemCount(proxy)
    require(U32.is_eq(Qt.Int32.word(count), 2), "Scatter array was not copied")
    seen: String <- Qt.QObject.objectName(probe)
    require(String.eq(seen, "2"), "DataVisualization signal did not reach Bend")
    snapshot: List<&2, Qt.DataVisualization.QScatterDataItem> <- Qt.DataVisualization.QScatterDataProxy.array(proxy)
    Qt.DataVisualization.QScatterDataProxy.resetArray(proxy, [])
    scatter_snapshot(snapshot)

def rejected(-A: Type, expected: U32, result: Result<&1, &1, U32 & String, A>) -> Qt.Action(Unit):
  match result:
    case Fail{(code, message)}: require(U32.is_eq(code, expected), message)
    case Done{value}: Qt.Action.fail(Unit, 1, "Expected Qt to reject an unsafe call")

def sets() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +series: Qt.Charts.QBarSeries <- Qt.Charts.QBarSeries.new()
    +first: Qt.Charts.QBarSet <- Qt.Charts.QBarSet.new("first")
    +second: Qt.Charts.QBarSet <- Qt.Charts.QBarSet.new("second")
    Qt.Charts.QBarSet.append_2_F64(first, Qt.F64{0, 1072693248})
    value: Qt.F64 <- Qt.Charts.QBarSet.op_at(first, Qt.Int32{0})
    require(U32.is_eq(Qt.F64.hi(value), 1072693248), "Bar indexing changed the value")
    outside: Result<&1, &1, U32 & String, Qt.F64> <- Qt.Action.attempt(Qt.F64, Qt.Charts.QBarSet.op_at(first, Qt.Int32{1}))
    rejected(Qt.F64, 34, outside)
    added: Bool <- Qt.Charts.QBarSeries.append_2_List_Charts_QBarSet(series, [first, second])
    require(added, "Bulk append failed")
    denied: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.Charts.QBarSet.destroy(first))
    rejected(Unit, 1, denied)
    taken: Bool <- Qt.Charts.QBarSeries.take(series, first)
    require(taken, "Taking a bar set failed")
    Qt.Charts.QBarSet.destroy(first)
    +boxes: Qt.Charts.QBoxPlotSeries <- Qt.Charts.QBoxPlotSeries.new()
    +box: Qt.Charts.QBoxSet <- Qt.Charts.QBoxSet.new()
    inserted: Bool <- Qt.Charts.QBoxPlotSeries.insert(boxes, Qt.Int32{0}, box)
    require(inserted, "Inserting a box set failed")
    removed: Bool <- Qt.Charts.QBoxPlotSeries.take(boxes, box)
    require(removed, "Taking a box set failed")
    Qt.Charts.QBoxSet.destroy(box)
    +candles: Qt.Charts.QCandlestickSeries <- Qt.Charts.QCandlestickSeries.new()
    candle: Qt.Charts.QCandlestickSet <- Qt.Charts.QCandlestickSet.new()
    accepted: Bool <- Qt.Charts.QCandlestickSeries.append_2_Charts_QCandlestickSet(candles, candle)
    require(accepted, "Appending a candlestick failed")
    +pie: Qt.Charts.QPieSeries <- Qt.Charts.QPieSeries.new()
    +slice: Qt.Charts.QPieSlice <- Qt.Charts.QPieSlice.new()
    sliced: Bool <- Qt.Charts.QPieSeries.append_2_Charts_QPieSlice(pie, slice)
    require(sliced, "Appending a slice failed")
    detached: Bool <- Qt.Charts.QPieSeries.take(pie, slice)
    require(detached, "Taking a slice failed")
    Qt.Charts.QPieSlice.destroy(slice)

def axes() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +chart: Qt.Charts.QChart <- Qt.Charts.QChart.new()
    +axis: Qt.Charts.QValueAxis <- Qt.Charts.QValueAxis.new()
    +base: Qt.Charts.QAbstractAxis = Qt.Charts.QValueAxis.as_QAbstractAxis(axis)
    Qt.Charts.QChart.addAxis(chart, base, Qt.Qt.AlignmentFlag.AlignBottom())
    same: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.Charts.QChart.setAxisX(chart, base, None{}))
    rejected(Unit, 22, same)
    Qt.Charts.QChart.removeAxis(chart, base)
    +polar: Qt.Charts.QPolarChart <- Qt.Charts.QPolarChart.new()
    Qt.Charts.QPolarChart.addAxis_3_Charts_QPolarChart_PolarOrientation(polar, base, Qt.Charts.QPolarChart.PolarOrientation.PolarOrientationAngular())
    Qt.Charts.QPolarChart.removeAxis(polar, base)
    Qt.Charts.QValueAxis.destroy(axis)
    replacement: Qt.Charts.QValueAxis <- Qt.Charts.QValueAxis.new()
    Qt.Charts.QChart.setAxisY(chart, Qt.Charts.QValueAxis.as_QAbstractAxis(replacement), None{})

def graph() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +view: Qt.DataVisualization.Q3DBars <- Qt.DataVisualization.Q3DBars.new_2(None{}, None{})
    ready: Bool <- Qt.DataVisualization.Q3DBars.hasContext(view)
    require(ready, "The 3D graph test requires an OpenGL context")
    +axis: Qt.DataVisualization.QCategory3DAxis <- Qt.DataVisualization.QCategory3DAxis.new()
    +base: Qt.DataVisualization.QAbstract3DAxis = Qt.DataVisualization.QCategory3DAxis.as_QAbstract3DAxis(axis)
    Qt.DataVisualization.Q3DBars.addAxis(view, base)
    Qt.DataVisualization.Q3DBars.releaseAxis(view, base)
    Qt.DataVisualization.QCategory3DAxis.destroy(axis)
    +numeric: Qt.DataVisualization.QValue3DAxis <- Qt.DataVisualization.QValue3DAxis.new()
    +number: Qt.DataVisualization.QAbstract3DAxis = Qt.DataVisualization.QValue3DAxis.as_QAbstract3DAxis(numeric)
    Qt.DataVisualization.Q3DBars.addAxis(view, number)
    Qt.DataVisualization.Q3DBars.releaseAxis(view, number)
    Qt.DataVisualization.QValue3DAxis.destroy(numeric)
    +theme: Qt.DataVisualization.Q3DTheme <- Qt.DataVisualization.Q3DTheme.new()
    Qt.DataVisualization.Q3DBars.addTheme(view, theme)
    Qt.DataVisualization.Q3DBars.releaseTheme(view, theme)
    Qt.DataVisualization.Q3DTheme.destroy(theme)
    +handler: Qt.DataVisualization.Q3DInputHandler <- Qt.DataVisualization.Q3DInputHandler.new()
    +input: Qt.DataVisualization.QAbstract3DInputHandler = Qt.DataVisualization.Q3DInputHandler.as_QAbstract3DInputHandler(handler)
    Qt.DataVisualization.Q3DBars.addInputHandler(view, input)
    Qt.DataVisualization.Q3DBars.releaseInputHandler(view, input)
    Qt.DataVisualization.Q3DInputHandler.destroy(handler)
    +item: Qt.DataVisualization.QCustom3DItem <- Qt.DataVisualization.QCustom3DItem.new()
    index: Qt.Int32 <- Qt.DataVisualization.Q3DBars.addCustomItem(view, item)
    Qt.DataVisualization.Q3DBars.releaseCustomItem(view, item)
    Qt.DataVisualization.QCustom3DItem.destroy(item)
    formatter: Qt.DataVisualization.QValue3DAxisFormatter <- Qt.DataVisualization.QValue3DAxisFormatter.new()
    +copy: Qt.DataVisualization.QValue3DAxisFormatter <- Qt.DataVisualization.QValue3DAxisFormatter.new()
    Qt.DataVisualization.QValue3DAxisFormatter.populateCopy(formatter, copy)
    log: Qt.DataVisualization.QLogValue3DAxisFormatter <- Qt.DataVisualization.QLogValue3DAxisFormatter.new()
    wrong: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.DataVisualization.QLogValue3DAxisFormatter.populateCopy(log, copy))
    rejected(Unit, 22, wrong)
    Qt.DataVisualization.QValue3DAxisFormatter.destroy(copy)

def texture_changed(probe: Qt.QObject, data: List<&2, U32>) -> Qt.Action(Unit):
  match data:
    case 1 <> 2 <> 3 <> 255 <> Nil{}: Qt.QObject.setObjectName(probe, "texture")
    case _: Qt.Action.fail(Unit, 1, "Wrong texture notification")

def volume() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +volume: Qt.DataVisualization.QCustom3DVolume <- Qt.DataVisualization.QCustom3DVolume.new()
    +probe: Qt.QObject <- Qt.QObject.new()
    connection: Qt.Connection <- Qt.Signal.connect(~Qt.DataVisualization.QCustom3DVolume.textureDataChanged(), ~Qt.QObject, ~texture_changed, volume, probe)
    Qt.DataVisualization.QCustom3DVolume.setTextureDimensions(volume, Qt.Int32{1}, Qt.Int32{1}, Qt.Int32{1})
    short: Result<&1, &1, U32 & String, Unit> <- Qt.Action.attempt(Unit, Qt.DataVisualization.QCustom3DVolume.setTextureData(volume, [1]))
    rejected(Unit, 34, short)
    Qt.DataVisualization.QCustom3DVolume.setTextureData(volume, [1, 2, 3, 255])
    seen: String <- Qt.QObject.objectName(probe)
    require(String.eq(seen, "texture"), "Missing texture change")
    snapshot: List<&2, U32> <- Qt.DataVisualization.QCustom3DVolume.textureData(volume)
    texture_changed(probe, snapshot)

def check_row(row: List<&2, Qt.DataVisualization.QBarDataItem>) -> Qt.Action(Unit):
  match row:
    case item <> Nil{}: do Qt.Action<Unit>:
      value: Qt.F64 <- Qt.DataVisualization.QBarDataItem.value(item)
      require(U32.is_eq(Qt.F64.hi(value), 1078263808), "Row snapshot expired")
    case _: Qt.Action.fail(Unit, 1, "Wrong row size")

def bars() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +proxy: Qt.DataVisualization.QBarDataProxy <- Qt.DataVisualization.QBarDataProxy.new()
    +item: Qt.DataVisualization.QBarDataItem <- Qt.DataVisualization.QBarDataItem.new_1_F64(Qt.F64{0, 1078263808})
    index: Qt.Int32 <- Qt.DataVisualization.QBarDataProxy.addRow(proxy, [item])
    Qt.DataVisualization.QBarDataProxy.resetArray_2(proxy, [[item], [item]])
    Qt.DataVisualization.QBarDataItem.release(item)
    count: Qt.Int32 <- Qt.DataVisualization.QBarDataProxy.rowCount(proxy)
    require(U32.is_eq(Qt.Int32.word(count), 2), "Bar rows were not copied")
    +snapshot: Qt.DataVisualization.QBarDataItem <- Qt.Action.requireSome(Qt.DataVisualization.QBarDataItem, Qt.DataVisualization.QBarDataProxy.itemAt_3(proxy, Qt.Int32{1}, Qt.Int32{0}))
    row: List<&2, Qt.DataVisualization.QBarDataItem> <- Qt.DataVisualization.QBarDataProxy.rowAt(proxy, Qt.Int32{1})
    Qt.DataVisualization.QBarDataProxy.resetArray(proxy)
    check_row(row)
    bad: Result<&1, &1, U32 & String, List<&2, Qt.DataVisualization.QBarDataItem>> <- Qt.Action.attempt(List<&2, Qt.DataVisualization.QBarDataItem>, Qt.DataVisualization.QBarDataProxy.rowAt(proxy, Qt.Int32{0}))
    rejected(List<&2, Qt.DataVisualization.QBarDataItem>, 34, bad)
    value: Qt.F64 <- Qt.DataVisualization.QBarDataItem.value(snapshot)
    require(U32.is_eq(Qt.F64.hi(value), 1078263808), "Bar snapshot expired after replacing its array")

def surface() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    +proxy: Qt.DataVisualization.QSurfaceDataProxy <- Qt.DataVisualization.QSurfaceDataProxy.new()
    position: Qt.QVector3D <- Qt.QVector3D.new()
    +item: Qt.DataVisualization.QSurfaceDataItem <- Qt.DataVisualization.QSurfaceDataItem.new_1_QVector3D(position)
    index: Qt.Int32 <- Qt.DataVisualization.QSurfaceDataProxy.addRow(proxy, [item])
    Qt.DataVisualization.QSurfaceDataProxy.resetArray(proxy, [[item], [item]])
    Qt.DataVisualization.QSurfaceDataItem.release(item)
    count: Qt.Int32 <- Qt.DataVisualization.QSurfaceDataProxy.rowCount(proxy)
    require(U32.is_eq(Qt.Int32.word(count), 2), "Surface rows were not copied")
    snapshot: List<&2, List<&2, Qt.DataVisualization.QSurfaceDataItem>> <- Qt.DataVisualization.QSurfaceDataProxy.array(proxy)
    Qt.DataVisualization.QSurfaceDataProxy.resetArray(proxy, [])
    surface_snapshot(snapshot)

def checks() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    Qt.scoped(Unit, charts())
    Qt.scoped(Unit, sets())
    Qt.scoped(Unit, axes())
    Qt.scoped(Unit, graph())
    Qt.scoped(Unit, volume())
    Qt.scoped(Unit, scatter())
    Qt.scoped(Unit, bars())
    Qt.scoped(Unit, surface())
    live: U32 <- Qt.Runtime.liveObjects()
    require(U32.is_eq(live, 0), "Charts or DataVisualization objects leaked")
    Qt.Action.lift(Unit, IO.print("QT612_LEGACY_CHARTS_OK chart=1 signals=1 ownership=1 scatter=1 bars=1 surface=1 snapshots=1 cleanup=1"))

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, Qt.QApplication.with(Unit, Qt.QApplication.new(), application => checks())))
