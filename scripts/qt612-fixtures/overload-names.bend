import Base
import ../../packages/qt612/qt.bend as Qt

def require(ok: Bool, message: String) -> Qt.Action(Unit):
  match ok:
    case True{}: Qt.Action.pure(Unit, Unit{})
    case False{}: Qt.Action.fail(Unit, 1, message)

def label_numbers(+label: Qt.QLabel) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    Qt.QLabel.setNum_2_Int32(label, Qt.Int32{17})
    whole: String <- Qt.QLabel.text(label)
    require(String.eq(whole, "17"), "integer label overload changed the displayed number")
    decimal: Qt.F64 <- Qt.F64.fromString("2.5")
    Qt.QLabel.setNum_2_F64(label, decimal)
    fractional: String <- Qt.QLabel.text(label)
    require(String.eq(fractional, "2.5"), "floating-point label overload lost the fraction")

def layout_overloads(+box: Qt.QBoxLayout) -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    first: Qt.QVBoxLayout <- Qt.QVBoxLayout.new()
    second: Qt.QVBoxLayout <- Qt.QVBoxLayout.new()
    Qt.QBoxLayout.addLayout_2(box, Qt.QVBoxLayout.as_QLayout(first))
    Qt.QBoxLayout.addLayout_3(box, Qt.QVBoxLayout.as_QLayout(second), Qt.Int32{7})
    default_stretch: Qt.Int32 <- Qt.QBoxLayout.stretch(box, Qt.Int32{0})
    stretch: Qt.Int32 <- Qt.QBoxLayout.stretch(box, Qt.Int32{1})
    require(U32.is_eq(Qt.Int32.word(default_stretch), 0) && U32.is_eq(Qt.Int32.word(stretch), 7), "layout overload lost the default or explicit stretch")

def check_overloads() -> Qt.Action(Unit):
  do Qt.Action<Unit>:
    app: Qt.QApplication <- Qt.QApplication.new()
    Qt.QLabel.with(Unit, Qt.QLabel.new(), label => label_numbers(label))
    Qt.QBoxLayout.with(Unit, Qt.QBoxLayout.new(Qt.QBoxLayout.Direction.TopToBottom()), box => layout_overloads(box))
    +button: Qt.QPushButton <- Qt.QPushButton.new_1_String("Resize")
    Qt.QPushButton.resize_3(button, Qt.Int32{80}, Qt.Int32{30})
    width: Qt.Int32 <- Qt.QPushButton.width(button)
    require(U32.is_eq(Qt.Int32.word(width), 80), "wrong width after resizing by dimensions")
    size: Qt.QSize <- Qt.QSize.new_2(Qt.Int32{100}, Qt.Int32{50})
    Qt.QPushButton.resize(button, size)
    height: Qt.Int32 <- Qt.QPushButton.height(button)
    require(U32.is_eq(Qt.Int32.word(height), 50), "wrong height after resizing by QSize")
    url: Qt.QUrl <- Qt.QUrl.new_1_String("https://example.org/path")
    port: Qt.Int32 <- Qt.QUrl.port_2(url, Qt.Int32{443})
    require(U32.is_eq(Qt.Int32.word(port), 443), "wrong port fallback")
    value: Qt.QJsonValue <- Qt.QJsonValue.new_1_Bool(True{})
    fallback: Qt.Int32 <- Qt.QJsonValue.toInt_2(value, Qt.Int32{57})
    require(U32.is_eq(Qt.Int32.word(fallback), 57), "wrong JSON fallback")
    left: Qt.QPoint <- Qt.QPoint.new_2(Qt.Int32{1}, Qt.Int32{2})
    right: Qt.QPoint <- Qt.QPoint.new_2(Qt.Int32{4}, Qt.Int32{8})
    sum: Qt.QPoint <- Qt.QPoint.op_add_2(left, right)
    x: Qt.Int32 <- Qt.QPoint.x(sum)
    require(U32.is_eq(Qt.Int32.word(x), 5), "wrong point addition")
    +img: Qt.QImage <- Qt.QImage.new_3(Qt.Int32{8}, Qt.Int32{8}, Qt.QImage.Format.Format_ARGB32())
    white: Qt.QColor <- Qt.QColor.fromRgb_3(Qt.Int32{255}, Qt.Int32{255}, Qt.Int32{255})
    Qt.QImage.fill_2_QColor(img, white)
    device: Qt.QPaintDevice <- Qt.QImage.as_QPaintDevice(img)
    +painter: Qt.QPainter <- Qt.QPainter.new_1(device)
    +line: Qt.QLine <- Qt.QLine.new_4(Qt.Int32{1}, Qt.Int32{1}, Qt.Int32{4}, Qt.Int32{1})
    Qt.QPainter.drawLine_2_QLine(painter, line)
    second: Qt.QLine <- Qt.QLine.new_4(Qt.Int32{1}, Qt.Int32{4}, Qt.Int32{4}, Qt.Int32{4})
    fractional: Qt.QLineF <- Qt.QLineF.new_1_QLine(second)
    Qt.QPainter.drawLine_2_QLineF(painter, fractional)
    ended: Bool <- Qt.QPainter.end(painter)
    require(ended, "painter failed")
    color: Qt.QColor <- Qt.QImage.pixelColor_3(img, Qt.Int32{2}, Qt.Int32{1})
    red: Qt.Int32 <- Qt.QColor.red(color)
    require(U32.is_eq(Qt.Int32.word(red), 0), "wrong line pixel")
    second_color: Qt.QColor <- Qt.QImage.pixelColor_3(img, Qt.Int32{2}, Qt.Int32{4})
    second_red: Qt.Int32 <- Qt.QColor.red(second_color)
    require(U32.is_eq(Qt.Int32.word(second_red), 0), "wrong floating-point line pixel")
    packed: Qt.QColor <- Qt.QColor.fromRgba(4278256131)
    blue: Qt.Int32 <- Qt.QColor.blue(packed)
    require(U32.is_eq(Qt.Int32.word(blue), 3), "wrong packed RGBA overload")
    Qt.Action.lift(Unit, IO.print("QT612_OVERLOAD_NAMES_OK"))

def main() -> IO(Unit):
  IO.try(Unit, Qt.run(Unit, check_overloads()))
