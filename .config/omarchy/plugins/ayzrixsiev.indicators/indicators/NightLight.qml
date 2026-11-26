import QtQuick
import qs.Commons
import qs.Ui

BarIndicator {
  id: root

  readonly property var nightlightService: bar?.shell?.firstPartyServiceFor("omarchy.nightlight")

  active: nightlightService ? nightlightService.enabled : false
  activeText: "󰔎"
  inactiveText: "󰔎"
  activeTooltipText: "Day Light"
  inactiveTooltipText: "Night Light"

  function toggle() {
    if (root.nightlightService) root.nightlightService.setNightlight(!root.active)
  }

  onPressed: function() { root.toggle() }

  // Match the roomier sizing used by Dnd and Reminder.
  fontSize: Style.font.bodySmall
  horizontalMargin: 8
  fixedWidth: vertical ? -1 : Style.bar.iconSlot
}
