// Ghost Catalog: SOM-DOC-11056 | somacomarchy.removeyourdata | SoMaCoSF
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell.Io
import qs.Commons

// somacomarchy.removeyourdata as CONTAINER CONTENT
// (SOM-DOC-11054 §3, SOM-DOC-11056): the component the panel
// container loads when a ryd instance is displayed. It owns
// no window and no header — the container's chrome carries
// those — and it renders this surface's standing from its
// own probe: the queue's counts, the engine's pin and patch
// standing, the dashboard's state.
//
// COUNTS ONLY (SOM-DOC-11017 §2, the restrictive pole): this
// component renders what the probe renders — tallies and
// deadlines, never a name, a broker, or a case detail. The
// contained act is the panel's own primary verb,
// bin/ryd-next (the next pass — it sends nothing; drafts
// wait for the person, exactly as in the standalone panel),
// bound to Ctrl+N per the SOM-DOC-11058 map the registration
// declares in full.
//
// What stays standalone in v1: the chat (ask/drive — the
// embedded pattern of SOM-DOC-11017, in the panel's own
// Chat tab) and the web dashboard (CT20/OPEN-4: the
// dashboard is not container content in v1). The
// registration therefore declares no adapter and no
// artifacts — see BUILD.md for the reasoning.
//
// The container hands the instance context in through the
// `containerContext` property ({surface, panelId, instanceId,
// sessionUuid, pluginRoot, capabilities}) after loading.
//
// Every text element is a read-only TextEdit with
// selectByMouse (CT7). QML rendering is UNVERIFIED until the
// box, the fleet's standing grade.
Item {
  id: root

  property var containerContext: null

  readonly property string pluginDir: {
    var url = String(Qt.resolvedUrl("."))
    return url.replace(/^file:\/\//, "")
  }
  readonly property string nextPath: pluginDir + "bin/ryd-next"

  property bool passBusy: false
  property string passNotice: ""

  Probe {
    id: probe
    intervalSec: 60
  }

  Shortcut {
    sequence: "Ctrl+N"
    onActivated: root.nextPass()
  }

  function nextPass() {
    if (passBusy) return
    passBusy = true
    passNotice = "running the next pass…"
    passProcess.running = true
  }

  Process {
    id: passProcess
    running: false
    command: [root.nextPath]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        root.passBusy = false
        var lines = String(text || "").trim().split("\n")
          .filter(function (s) { return s.trim() !== "" })
        root.passNotice = lines.length
          ? lines.slice(0, 3).join("\n")
          : "the pass returned no output."
        probe.refresh()
      }
    }
    stderr: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var line = String(text || "").trim().split("\n")[0]
        if (line) {
          root.passBusy = false
          root.passNotice = line
        }
      }
    }
  }

  Flickable {
    anchors.fill: parent
    contentWidth: width
    contentHeight: col.implicitHeight
    clip: true
    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

    ColumnLayout {
      id: col
      width: parent.width
      spacing: Style.space(8)

      TextEdit {
        Layout.fillWidth: true
        text: "Remove Your Data — the broker-removal "
          + "campaign: what needs you, what is waiting on a "
          + "statutory clock, and what is gone. Counts only — "
          + "this surface never shows a name or a case detail."
        readOnly: true
        selectByMouse: true
        color: Color.foreground
        font.pixelSize: Style.font.body
        wrapMode: TextEdit.Wrap
      }

      TextEdit {
        Layout.fillWidth: true
        visible: root.containerContext !== null
        text: root.containerContext
          ? "instance " + String(root.containerContext.instanceId)
            + " · session "
            + String(root.containerContext.sessionUuid)
            + " · panel " + String(root.containerContext.panelId)
          : ""
        readOnly: true
        selectByMouse: true
        color: Color.accent
        font.pixelSize: Style.font.caption
        wrapMode: TextEdit.Wrap
      }

      TextEdit {
        Layout.fillWidth: true
        text: probe.queue
          ? "Queue — " + String(probe.needsYou) + " need you"
            + " · " + String(probe.waiting) + " waiting"
            + " · " + String(probe.overdue) + " overdue"
            + " · " + String(probe.gone) + " gone"
            + " · " + String(probe.openClocks)
            + " open clocks"
            + (probe.nextDue
               ? " · next due " + String(probe.nextDue) : "")
          : "Queue — no workspace yet: intake has not created "
            + "one, so there are no counts to show."
        readOnly: true
        selectByMouse: true
        color: Color.foreground
        font.pixelSize: Style.font.body
        wrapMode: TextEdit.Wrap
      }

      TextEdit {
        Layout.fillWidth: true
        text: "Engine — "
          + (probe.installed
             ? "installed · pin " + probe.pinShort
               + " · " + probe.patchesLine
             : "not installed (the standalone panel's "
               + "ryd-install is the route)")
          + " · dashboard "
          + (probe.serverUp
             ? "up on port " + String(probe.port)
             : "down")
        readOnly: true
        selectByMouse: true
        color: Color.foreground
        font.pixelSize: Style.font.caption
        wrapMode: TextEdit.Wrap
      }

      TextEdit {
        Layout.fillWidth: true
        visible: probe.error !== ""
        text: probe.error
        readOnly: true
        selectByMouse: true
        color: Color.accent
        font.pixelSize: Style.font.caption
        wrapMode: TextEdit.Wrap
      }

      RowLayout {
        spacing: Style.space(8)
        Button {
          text: root.passBusy ? "Running…" : "Next pass"
          enabled: !root.passBusy && probe.installed
          onClicked: root.nextPass()
        }
        TextEdit {
          Layout.fillWidth: true
          text: root.passNotice
          visible: root.passNotice !== ""
          readOnly: true
          selectByMouse: true
          color: Color.accent
          font.pixelSize: Style.font.caption
          wrapMode: TextEdit.Wrap
        }
      }

      TextEdit {
        Layout.fillWidth: true
        text: "The next pass sends nothing — drafts wait for "
          + "the person, here as in the standalone panel. "
          + "Chat (ask / drive), intake, and the web "
          + "dashboard stay in the standalone panel in v1; "
          + "this seat is the campaign's standing plus its "
          + "one repeating act. No artifact door is "
          + "declared: this surface's law is counts only, "
          + "and its files stay behind its own panel."
        readOnly: true
        selectByMouse: true
        color: Color.foreground
        font.pixelSize: Style.font.caption
        wrapMode: TextEdit.Wrap
      }
    }
  }
}
