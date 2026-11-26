import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "ayzrixsiev.reminder"

  property int reminderCount: 0
  property string reminderTooltip: ""

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  Process {
    id: jsonProc
    command: ["omarchy-reminder", "show", "--json"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var data = Util.parseModuleJson(text)
        root.reminderCount = Number(data.count || 0)
        root.reminderTooltip = String(data.tooltip || "")
      }
    }
    onExited: function(exitCode) {
      if (exitCode !== 0) {
        root.reminderCount = 0
        root.reminderTooltip = ""
      }
    }
  }

  // The omarchy-reminder script broadcasts refresh to the stock indicators
  // IPC target, which never reaches this widget; poll instead so the bell
  // clears itself once a reminder fires.
  Timer {
    interval: 10000
    running: true
    repeat: true
    onTriggered: if (!jsonProc.running) jsonProc.running = true
  }

  Component.onCompleted: jsonProc.running = true

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "󰢌"
    tooltipText: root.reminderTooltip || "Reminders"
    fontSize: Style.font.body
    horizontalMargin: 12
    slotSize: 44
    opacity: root.reminderCount > 0 ? 1 : 0.45

    onPressed: function() {
      if (root.reminderCount > 0) Quickshell.execDetached(["omarchy-reminder", "show"])
      else Quickshell.execDetached(["omarchy-reminder", "-i"])
    }
  }
}
