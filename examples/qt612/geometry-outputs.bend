import Base
import ../../packages/qt612/qt.bend as Qt

def require(ok: Bool, message: String) -> Qt.Action(Unit):
  match ok:
    case True{}: Qt.Action.pure(Unit, Unit{})
    case False{}: Qt.Action.fail(Unit, 1, message)

def check(result: Qt.QGraphicsItem.isBlockedByModalPanel.Result, panel: Qt.QGraphicsItem) -> Qt.Action(Unit):
  match result:
    case Qt.QGraphicsItem.isBlockedByModalPanel.Result{result, Some{blocker}}:
      require(result && U32.is_eq(Qt.QGraphicsItem.word(blocker), Qt.QGraphicsItem.word(panel)), "Modal panel output did not preserve native identity")
    case Qt.QGraphicsItem.isBlockedByModalPanel.Result{result, None{}}:
      Qt.Action.fail(Unit, 1, "Blocked item returned no modal panel")

def unblocked(result: Qt.QGraphicsItem.isBlockedByModalPanel.Result) -> Qt.Action(Unit):
  match result:
    case Qt.QGraphicsItem.isBlockedByModalPanel.Result{False{}, None{}}: Qt.Action.pure(Unit, Unit{})
    case _: Qt.Action.fail(Unit, 1, "An unblocked item returned a modal panel")

def scene(+scene: Qt.QGraphicsScene, +target: Qt.QGraphicsRectItem, +panel: Qt.QGraphicsRectItem) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    before: Qt.QGraphicsItem.isBlockedByModalPanel.Result <- Qt.QGraphicsItem.isBlockedByModalPanel(Qt.QGraphicsRectItem.as_QGraphicsItem(target))
    unblocked(before)
    Qt.QGraphicsScene.addItem(scene, Qt.QGraphicsRectItem.as_QGraphicsItem(target))
    Qt.QGraphicsScene.addItem(scene, Qt.QGraphicsRectItem.as_QGraphicsItem(panel))
    Qt.QGraphicsRectItem.setFlag__QGraphicsItem_GraphicsItemFlag_Bool(panel, Qt.QGraphicsItem.GraphicsItemFlag.ItemIsPanel(), True{})
    Qt.QGraphicsRectItem.setPanelModality(panel, Qt.QGraphicsItem.PanelModality.SceneModal())
    result: Qt.QGraphicsItem.isBlockedByModalPanel.Result <- Qt.QGraphicsItem.isBlockedByModalPanel(Qt.QGraphicsRectItem.as_QGraphicsItem(target))
    check(result, Qt.QGraphicsRectItem.as_QGraphicsItem(panel))

def demo() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    Qt.QGraphicsScene.with(Unit, Qt.QGraphicsScene.new(), value =>
      Qt.QGraphicsRectItem.with(Unit, Qt.QGraphicsRectItem.new(), target =>
        Qt.QGraphicsRectItem.with(Unit, Qt.QGraphicsRectItem.new(), panel => scene(value, target, panel))))
    objects: U32 <- Qt.Runtime.liveObjects()
    require(U32.is_eq(objects, 0), "Geometry output ownership leaked resources")
    Qt.Action.lift(Unit, IO.print("QT612_GEOMETRY_OUTPUTS_OK panel_identity=1 cleanup=1"))

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, Qt.QApplication.with(Unit, Qt.QApplication.new(), application => demo())))
