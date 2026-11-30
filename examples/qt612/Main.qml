import QtQuick
import Example 1.0

Window {
    width: 320
    height: 160
    visible: true
    title: "Bend greeting"

    Text {
        anchors.centerIn: parent
        text: Greeting.message
    }
}
