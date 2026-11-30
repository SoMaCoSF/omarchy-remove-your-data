// Ghost Catalog: SOM-DOC-10974 | somacomarchy.removeyourdata | SoMaCoSF
import QtQuick
import Quickshell
import qs.Commons
import qs.Ui

// somacomarchy.removeyourdata bar widget: one glanceable line of removal
// campaign state, counts only.
//
//   alert    -> gold dot + the counts that need the person
//               (overdue first, then needs-you)
//   calm     -> dimmed circle + "ryd" (engine in, nothing due)
//   stopped  -> "ryd" dimmed (engine in, dashboard not serving;
//               the dashboard is not the campaign, so this is calm)
//   missing  -> "ryd" dimmed with a slash (engine not installed)
//
// Gold appears only in the alert state (estate rule: gold means
// live/active; here the active thing is a statutory clock that has
// run out or a case waiting on the person).
//
// Left click summons/hides the panel through the shell's documented
// IPC (omarchy-shell shell toggle <id>). Right click re-probes
// immediately.
//
// The widget runs its own Probe rather than depending on a service
// lookup: the same bridge pattern somacomarchy.tessera uses. See
// README "Honest seams".
BarWidget {
  id: root
  moduleName: "somacomarchy.removeyourdata"

  readonly property int refreshIntervalSec: Number(setting("refreshIntervalSec", 60))

  Probe {
    id: probe
    intervalSec: Math.max(root.refreshIntervalSec, 30)
  }

  readonly property bool alert: probe.alert
  readonly property string label: {
    if (probe.state === "missing") return "ryd ✕"
    if (probe.state === "unknown") return "ryd …"
    if (probe.alert) {
      var parts = []
      if (probe.overdue > 0) parts.push(probe.overdue + " overdue")
      if (probe.needsYou > 0) parts.push(probe.needsYou + " need you")
      return "ryd · " + parts.join(" · ")
    }
    return "ryd"
  }

  visible: true
  implicitWidth: row.implicitWidth + Style.space(14)
  implicitHeight: barSize

  Row {
    id: row
    anchors.centerIn: parent
    spacing: Style.space(6)

    Text {
      anchors.verticalCenter: parent.verticalCenter
      text: root.alert ? "●" : "○"
      color: root.alert ? Color.accent : Qt.darker(root.bar.barForeground, 1.6)
      font.family: root.bar.fontFamily
      font.pixelSize: Style.font.caption
    }

    Text {
      anchors.verticalCenter: parent.verticalCenter
      text: root.label
      color: root.alert ? root.bar.barForeground
        : Qt.darker(root.bar.barForeground, 1.45)
      font.family: root.bar.fontFamily
      font.pixelSize: Style.font.body
    }
  }

  MouseArea {
    anchors.fill: parent
    acceptedButtons: Qt.LeftButton | Qt.RightButton
    onClicked: function (mouse) {
      if (mouse.button === Qt.RightButton) {
        probe.refresh()
      } else {
        Quickshell.execDetached(["omarchy-shell", "shell", "toggle",
                                 "somacomarchy.removeyourdata", "{}"])
      }
    }
  }
}
