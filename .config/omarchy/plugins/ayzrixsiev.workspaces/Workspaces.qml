import QtQuick
import QtQuick.Layouts
import Quickshell.Hyprland
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "ayzrixsiev.workspaces"

  function workspaceById(id) {
    var values = Hyprland.workspaces.values
    for (var i = 0; i < values.length; i++) {
      if (values[i].id === id) return values[i]
    }

    return null
  }

  function workspaceIds() {
    var ids = [1, 2, 3, 4, 5]
    var values = Hyprland.workspaces.values

    for (var i = 0; i < values.length; i++) {
      var id = values[i].id
      if (id > 0 && id <= 10 && ids.indexOf(id) === -1) ids.push(id)
    }

    ids.sort(function(left, right) { return left - right })
    return ids
  }

  function focusWorkspace(id) {
    if (!root.bar) return
    root.bar.run("hyprctl dispatch " + Util.shellQuote("hl.dsp.focus({ workspace = \"" + id + "\" })"))
  }

  // Waybar drew #workspaces as one bordered pill with the buttons padded
  // inside it (padding 4px 6px, buttons margin 0 3px). The bar's own pill is
  // inset from this slot by half the module gap, so the padding that ends up
  // inside the pill is edgePad minus that inset.
  readonly property real edgePad: root.vertical ? 0 : Style.space(14)
  readonly property real buttonExtent: Style.space(27)

  implicitWidth: root.vertical ? root.barSize : grid.implicitWidth + edgePad * 2
  implicitHeight: root.vertical ? grid.implicitHeight : root.barSize

  GridLayout {
    id: grid
    anchors.fill: parent
    anchors.leftMargin: root.edgePad
    anchors.rightMargin: root.edgePad
    columns: root.vertical ? 1 : root.workspaceIds().length
    columnSpacing: root.vertical ? 0 : Style.space(5)
    rowSpacing: root.vertical ? Style.space(2) : 0

    Repeater {
      model: root.workspaceIds()

      WidgetButton {
        id: workspaceButton
        required property int modelData

        readonly property var workspace: root.workspaceById(modelData)
        readonly property bool occupied: workspace !== null && workspace.toplevels.values.length > 0
        readonly property bool focused: Hyprland.focusedWorkspace !== null && Hyprland.focusedWorkspace.id === modelData
        readonly property bool hovered: hoverHandler.hovered

        bar: root.bar
        // Waybar kept the number on the focused workspace and inverted the
        // colours behind it, rather than swapping in a dot glyph.
        text: modelData === 10 ? "0" : String(modelData)
        // Subtle capsule highlight instead of an inverted fill: the number
        // keeps its normal colour.
        active: false
        opacity: occupied || focused || hovered ? 1 : 0.5
        horizontalMargin: 6
        verticalPadding: 6
        fixedWidth: root.vertical ? root.barSize : root.buttonExtent
        fixedHeight: root.vertical ? Style.space(22) : root.barSize
        onPressed: function() { root.focusWorkspace(modelData) }

        HoverHandler {
          id: hoverHandler
          cursorShape: Qt.PointingHandCursor
        }

        // Soft tint behind an unfocused workspace while hovering.
        Rectangle {
          z: -2
          anchors.centerIn: parent
          width: Style.space(30)
          height: Style.space(17)
          radius: Style.space(5)
          color: root.bar ? root.bar.foreground : Color.foreground
          opacity: workspaceButton.hovered && !workspaceButton.focused ? 0.18 : 0

          Behavior on opacity {
            NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
          }
        }

        // Capsule highlight behind the active number: muted lift of the
        // foreground over the dark bar, wider than tall, fully rounded ends,
        // no border. Fades and eases in so switching reads as one motion.
        Rectangle {
          z: -1
          anchors.centerIn: parent
          width: Style.space(27)
          height: Style.space(19)
          radius: Style.space(5)
          color: root.bar ? root.bar.foreground : Color.foreground
          opacity: workspaceButton.focused ? 0.32 : 0
          scale: workspaceButton.focused ? 1 : 0.85

          Behavior on opacity {
            NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
          }
          Behavior on scale {
            NumberAnimation { duration: 160; easing.type: Easing.OutCubic }
          }
        }
      }
    }
  }
}
