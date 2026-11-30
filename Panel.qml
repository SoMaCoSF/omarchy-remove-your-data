// Ghost Catalog: SOM-DOC-10974 | somacomarchy.removeyourdata | SoMaCoSF
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import qs.Commons

// somacomarchy.removeyourdata panel: the working surface of the harness.
//
// Summoned via `omarchy-shell shell summon somacomarchy.removeyourdata`
// (or a click on the bar widget, which toggles it). The shell
// contract, mirrored from somacomarchy.tessera: a panel entry point
// is an Item exposing open(payloadJson) and close(), and the Item
// must own its own FloatingWindow; a user-initiated window close is
// reported back through the injected `shell` facade so the host's
// open-state stays consistent.
//
// Everything shown is probe output (bin/ryd-probe): engine
// state and queue counts. The probe contract carries counts only,
// so nothing in this panel can display a broker name, a person, or
// an identifier. Actions run the plugin's own scripts:
// bin/ryd-serve for the dashboard lifecycle, bin/ryd-next
// for the upstream next pass (which prepares drafts for approval
// and sends nothing), bin/ryd-remind for a reminder check,
// bin/ryd-install / bin/ryd-update for the engine.
// Nothing here fakes a state: when the engine is absent the panel
// says so and the action buttons disable.
Item {
  id: root

  property var settings: ({})

  // Host-injected by the panel Loader (shell.pluginShellFor facade):
  // summon/hide/toggle scoped to this plugin. Null until injected.
  property var shell: null
  property bool closingFromHost: false

  readonly property bool opened: window.visible
  property string notice: ""

  readonly property string pluginDir: {
    var url = String(Qt.resolvedUrl("."))
    return url.replace(/^file:\/\//, "")
  }
  readonly property string servePath: pluginDir + "bin/ryd-serve"
  readonly property string nextPath: pluginDir + "bin/ryd-next"
  readonly property string askPath: pluginDir + "bin/ryd-ask"
  readonly property string remindPath: pluginDir + "bin/ryd-remind"
  readonly property string dashboardOpenPath: pluginDir + "bin/ryd-dashboard-open"
  readonly property string installPath: pluginDir + "bin/ryd-install"
  readonly property string updatePath: pluginDir + "bin/ryd-update"

  // Reminder row state. The cadence itself is a systemd user timer
  // (remove-your-data-remind.timer, installed by bin/ryd-install);
  // upstream has no daemon by design and the host supplies the
  // cadence. v0.1.0 reads the timer's enabled state directly and
  // shows the outcome of reminder runs triggered from this panel;
  // a persistent last-outcome line lands with the remind state
  // file (docs/DESIGN.md, seams).
  property string timerState: "timer state not read yet"
  property string lastRemind: ""

  function open(payloadJson) {
    window.visible = true
    probe.refresh()
    root.readTimerState()
  }

  // Host-initiated close (`shell hide`): flip visibility without
  // notifying the host back; it already knows.
  function close() {
    closingFromHost = true
    window.visible = false
    closingFromHost = false
  }

  // User-initiated close (window chrome / Esc): tell the shell so
  // its open-state map stays consistent.
  function requestClose() {
    if (shell && typeof shell.hide === "function") shell.hide("somacomarchy.removeyourdata")
    else window.visible = false
  }

  function readTimerState() {
    if (timerProcess.running) return
    timerProcess.running = true
  }

  // Open the dashboard: prefer bin/ryd-dashboard-open when the
  // build ships it; otherwise start the server and open the
  // loopback URL directly. The dashboard itself is upstream's,
  // served on 127.0.0.1 only, behind its Host-header checks.
  function openDashboard() {
    var cmd = "if [ -x '" + dashboardOpenPath + "' ]; then exec '"
      + dashboardOpenPath + "'; fi; '" + servePath
      + "' start >/dev/null 2>&1; xdg-open http://127.0.0.1:"
      + probe.port
    Quickshell.execDetached(["/bin/sh", "-c", cmd])
    root.notice = "dashboard opening at http://127.0.0.1:" + probe.port
    probe.refresh()
  }

  Probe {
    id: probe
    intervalSec: 30
  }

  Process {
    id: lifecycleProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        root.notice = String(text || "").trim()
        probe.refresh()
      }
    }
  }

  Process {
    id: engineProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        root.notice = String(text || "").trim()
        probe.refresh()
      }
    }
  }

  Process {
    id: nextProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        root.notice = String(text || "").trim()
        probe.refresh()
      }
    }
  }

  Process {
    id: askProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        root.notice = String(text || "").trim()
        probe.refresh()
      }
    }
  }

  Process {
    id: remindProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        root.lastRemind = String(text || "").trim()
        probe.refresh()
      }
    }
  }

  Process {
    id: timerProcess
    running: false
    command: ["systemctl", "--user", "is-enabled", "remove-your-data-remind.timer"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var v = String(text || "").trim()
        root.timerState = v === "enabled"
          ? "timer enabled: remove-your-data-remind.timer (cadence from the workspace settings)"
          : "timer not enabled (" + (v !== "" ? v : "no answer") + ")"
      }
    }
  }

  FloatingWindow {
    id: window
    title: "Remove Your Data"
    color: Color.popups.background
    implicitWidth: Math.min(560, Screen.width > 0 ? Screen.width - 40 : 560)
    implicitHeight: Math.min(640, Screen.height > 0 ? Screen.height - 60 : 640)
    visible: false

    onVisibleChanged: {
      if (!visible && !root.closingFromHost) root.requestClose()
    }

    Rectangle {
      anchors.fill: parent
      color: Color.popups.background
      radius: Style.cornerRadius
      focus: true
      Keys.onEscapePressed: root.requestClose()

      Flickable {
        id: flick
        anchors.fill: parent
        anchors.margins: Style.space(16)
        contentWidth: width
        contentHeight: panelCol.implicitHeight
        clip: true
        interactive: contentHeight > height
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      ColumnLayout {
      id: panelCol
      width: flick.width
      spacing: Style.space(10)

      RowLayout {
        Layout.fillWidth: true

        // The Imbue hex mark: a hexagon is an identity-bearing tile
        // in the estate's grammar, and gold means live/active. Here
        // the active state is the alert state: a statutory clock
        // past its date, or a case waiting on the person.
        Canvas {
          id: hexMark
          width: 22
          height: 22
          property bool live: probe.alert
          property bool spinning: lifecycleProcess.running
            || engineProcess.running || nextProcess.running
            || askProcess.running || remindProcess.running
          onLiveChanged: requestPaint()

          RotationAnimator on rotation {
            from: 0
            to: 360
            duration: 1400
            loops: Animation.Infinite
            running: hexMark.spinning
          }
          onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            ctx.beginPath()
            for (var i = 0; i < 6; i++) {
              var a = Math.PI / 3 * i + Math.PI / 6
              var x = width / 2 + (width / 2 - 2) * Math.cos(a)
              var y = height / 2 + (height / 2 - 2) * Math.sin(a)
              if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
            }
            ctx.closePath()
            ctx.lineWidth = 2
            ctx.strokeStyle = live ? "#C9A227"
              : String(Qt.darker(Color.foreground, 1.6))
            if (live) { ctx.fillStyle = "#C9A227"; ctx.fill() }
            ctx.stroke()
          }
        }

        Text {
          text: "REMOVE YOUR DATA"
          color: Color.accent
          font.pixelSize: Style.font.title
          font.bold: true
        }
        Text {
          Layout.fillWidth: true
          text: probe.state === "serving" ? "dashboard on 127.0.0.1:" + probe.port
            : probe.state === "missing" ? "engine not installed"
            : probe.state === "stopped" ? "engine in, dashboard stopped"
            : "probing …"
          color: Color.foreground
          font.pixelSize: Style.font.body
          horizontalAlignment: Text.AlignRight
        }
      }

      // KPI strip: the facts in one line, counts only, and a
      // stopped dashboard never reads as live in it.
      Text {
        Layout.fillWidth: true
        visible: probe.kpiLine !== ""
        text: probe.kpiLine
        color: Color.foreground
        font.family: "monospace"
        font.pixelSize: Style.font.caption
        elide: Text.ElideRight
      }

      Text {
        Layout.fillWidth: true
        visible: probe.state === "missing"
        text: "No remove-your-data engine is installed for this plugin. The Install button fetches the pinned upstream commit and applies the disclosed patch queue (docs/PATCHES.md), then reports the result here. The workspace it creates is mode 0700 and holds the removal ledger; nothing in it is shown in this panel."
        color: Color.foreground
        font.pixelSize: Style.font.body
        wrapMode: Text.Wrap
      }

      RowLayout {
        Layout.fillWidth: true
        visible: probe.state === "missing"
        spacing: Style.space(8)

        Button {
          text: engineProcess.running ? "Installing…" : "Install engine"
          enabled: !engineProcess.running
          onClicked: {
            engineProcess.command = [root.installPath]
            engineProcess.running = true
          }
        }

        Button {
          text: "Refresh"
          onClicked: probe.refresh()
        }
      }

      Text {
        Layout.fillWidth: true
        visible: root.notice !== ""
        text: root.notice
        color: Qt.darker(Color.foreground, 1.5)
        font.pixelSize: Style.font.caption
        wrapMode: Text.Wrap
      }

      Text {
        Layout.fillWidth: true
        visible: probe.error !== ""
        text: probe.error
        color: Color.urgent
        font.pixelSize: Style.font.bodySmall
        wrapMode: Text.Wrap
      }

      GroupBox {
        Layout.fillWidth: true
        title: "What's next"
        visible: probe.state !== "missing"

        ColumnLayout {
          anchors.fill: parent
          spacing: Style.space(8)

          // The engine's four queue groups, as counts. The same
          // grouping feeds the upstream dashboard, `next`, and the
          // report; the panel adds nothing and renames nothing.
          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(12)

            ColumnLayout {
              spacing: 0
              Text {
                text: String(probe.needsYou)
                color: Color.foreground
                font.pixelSize: Style.font.title
                font.bold: true
              }
              Text {
                text: "need you"
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
              }
            }

            ColumnLayout {
              spacing: 0
              Text {
                text: String(probe.waiting)
                color: Color.foreground
                font.pixelSize: Style.font.title
                font.bold: true
              }
              Text {
                text: "waiting"
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
              }
            }

            ColumnLayout {
              spacing: 0
              Text {
                text: String(probe.overdue)
                color: probe.overdue > 0 ? Color.accent : Color.foreground
                font.pixelSize: Style.font.title
                font.bold: true
              }
              Text {
                text: "overdue"
                color: probe.overdue > 0 ? Color.accent
                  : Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
              }
            }

            ColumnLayout {
              spacing: 0
              Text {
                text: String(probe.gone)
                color: Color.foreground
                font.pixelSize: Style.font.title
                font.bold: true
              }
              Text {
                text: "gone"
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
              }
            }

            Item { Layout.fillWidth: true }
          }

          Text {
            Layout.fillWidth: true
            text: "open clocks: " + probe.openClocks
              + (probe.nextDue !== "" ? "  ·  next due " + probe.nextDue
                                      : "  ·  no due date read")
            color: Color.foreground
            font.pixelSize: Style.font.body
          }

          Text {
            Layout.fillWidth: true
            text: "Overdue is computed at read time from each case's verified statutory deadline. A broker's claim of removal is not gone: gone is recorded only after a recheck finds the listing missing."
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Button {
              text: nextProcess.running ? "Running…" : "Run next pass"
              enabled: probe.installed && !nextProcess.running
              onClicked: {
                nextProcess.command = [root.nextPath]
                nextProcess.running = true
              }
            }

            Text {
              Layout.fillWidth: true
              text: "Prepares drafts for your approval. Nothing is sent."
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
              wrapMode: Text.Wrap
            }
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Button {
              text: askProcess.running ? "Asking…" : "Ask Tessera"
              enabled: probe.installed && !askProcess.running
              onClicked: {
                askProcess.command = [root.askPath]
                askProcess.running = true
              }
            }

            Button {
              text: "Drive with Tessera"
              enabled: probe.installed && !askProcess.running
              onClicked: {
                askProcess.command = [root.askPath, "--drive"]
                askProcess.running = true
              }
            }

            Text {
              Layout.fillWidth: true
              text: "The local model advises (Ask) or plans with the engine's recap (Drive). It executes nothing; you approve every act."
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
              wrapMode: Text.Wrap
            }
          }
        }
      }

      GroupBox {
        Layout.fillWidth: true
        title: "Reminder"
        visible: probe.state !== "missing"

        ColumnLayout {
          anchors.fill: parent
          spacing: Style.space(8)

          Text {
            Layout.fillWidth: true
            text: root.timerState
            color: Color.foreground
            font.pixelSize: Style.font.body
            wrapMode: Text.Wrap
          }

          Text {
            Layout.fillWidth: true
            visible: root.lastRemind !== ""
            text: root.lastRemind
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }

          Text {
            Layout.fillWidth: true
            text: "The reminder follows the engine's own notify rule: it speaks only when a case needs you or a clock is overdue. Waiting and gone stay in the log."
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Button {
              text: remindProcess.running ? "Checking…" : "Run reminder check"
              enabled: probe.installed && !remindProcess.running
              onClicked: {
                remindProcess.command = [root.remindPath]
                remindProcess.running = true
              }
            }

            Button {
              text: "Timer state"
              onClicked: root.readTimerState()
            }
          }
        }
      }

      GroupBox {
        Layout.fillWidth: true
        title: "Dashboard"
        visible: probe.state !== "missing"

        ColumnLayout {
          anchors.fill: parent
          spacing: Style.space(8)

          Text {
            Layout.fillWidth: true
            text: probe.serverUp
              ? "serving on 127.0.0.1:" + probe.port + " (loopback only, upstream's own server)"
              : "not serving. The dashboard is the place identifiers live; it opens only on loopback, from this button or a terminal."
            color: Color.foreground
            font.pixelSize: Style.font.body
            wrapMode: Text.Wrap
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Button {
              text: "Open dashboard"
              enabled: probe.installed
              onClicked: root.openDashboard()
            }

            Button {
              text: lifecycleProcess.running ? "Working…"
                : probe.serverUp ? "Stop dashboard" : "Start dashboard"
              enabled: probe.installed && !lifecycleProcess.running
              onClicked: {
                lifecycleProcess.command = [root.servePath,
                  probe.serverUp ? "stop" : "start"]
                lifecycleProcess.running = true
              }
            }
          }
        }
      }

      GroupBox {
        Layout.fillWidth: true
        title: "Engine"
        visible: probe.state !== "missing"

        ColumnLayout {
          anchors.fill: parent
          spacing: Style.space(8)

          Text {
            Layout.fillWidth: true
            text: "remove-your-data, pinned at " + probe.pin
              + " with " + probe.patchesLine + " from the disclosed patch queue (docs/PATCHES.md). A patch leaves the queue when upstream merges it."
            color: Color.foreground
            font.pixelSize: Style.font.body
            wrapMode: Text.Wrap
          }

          Text {
            Layout.fillWidth: true
            visible: probe.workspace !== ""
            text: "workspace: " + probe.workspace
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            elide: Text.ElideRight
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Button {
              text: engineProcess.running ? "Updating…" : "Update engine"
              enabled: probe.installed && !engineProcess.running
              onClicked: {
                engineProcess.command = [root.updatePath]
                engineProcess.running = true
              }
            }

            Button {
              text: "Refresh"
              onClicked: probe.refresh()
            }
          }
        }
      }

      Text {
        Layout.fillWidth: true
        text: "Upstream: remove-your-data © 2026 Nick Newsom (@k7cfo), Apache-2.0. Hardening PRs by Fred Nix (@nixfred); the subset applied here is named in docs/PATCHES.md. Plugin by SoMaCoSF. Counts only in this panel: no names, no brokers, no identifiers."
        color: Qt.darker(Color.foreground, 1.5)
        font.pixelSize: Style.font.caption
        wrapMode: Text.Wrap
      }

      }
      }
    }
  }
}
