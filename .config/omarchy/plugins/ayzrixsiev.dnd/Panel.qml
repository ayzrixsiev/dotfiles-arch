import QtQuick
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "ayzrixsiev.dnd"

  readonly property var notificationService: bar ? bar.shell.firstPartyServiceFor("omarchy.notifications") : null
  readonly property bool dnd: notificationService ? notificationService.doNotDisturb : false

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰂛"
    tooltipText: root.dnd ? "Allow Notifications" : "Silence Notifications"
    fontSize: Style.font.body
    horizontalMargin: 12
    slotSize: 44
    // Bright when silenced, dim when notifications flow.
    opacity: root.dnd ? 1 : 0.45

    onPressed: function() {
      if (root.notificationService)
        root.notificationService.setDoNotDisturb(!root.notificationService.doNotDisturb)
    }
  }
}
