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
// bin/ryd-install / bin/ryd-update for the engine, and
// bin/ryd-update-check / bin/ryd-plugin-update for the plugin's
// own contract updates (SOM-DOC-11016), and bin/ryd-chat for the
// thread-aware chat (SOM-DOC-11017): turns assembled by the
// context adapter bin/ryd-chat-context, settings persisted by
// bin/ryd-chat-state, engine commands proposed by the model run
// only on the person's tap.
//
// SOM-DOC-11040 (panel standard, SOM-DOC-11033): the groups are
// TAB SEATS — Roster (What's next), Cases (Dashboard +
// Reminder), Chat, Updates (Updates + Engine), State (ST1–ST5,
// rendered from the probe and the check verb), Docs (DC1–DC4,
// the shipped docs read in-panel through bin/ryd-docs). The
// mechanism is the conversation panel's: a tab bar over
// visibility-gated sections, the active tab persisted as a
// panel control (the ui-state file's activeTab key), so the
// panel reopens on the tab it was left on. No group's behavior
// changed in the move; the seats are presentation only.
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
  readonly property string updateCheckPath: pluginDir + "bin/ryd-update-check"
  readonly property string pluginUpdatePath: pluginDir + "bin/ryd-plugin-update"
  readonly property string chatPath: pluginDir + "bin/ryd-chat"
  readonly property string chatStatePath: pluginDir + "bin/ryd-chat-state"
  readonly property string docsPath: pluginDir + "bin/ryd-docs"

  // Chat state (SOM-DOC-11017). The thread is bin/ryd-chat's
  // JSONL store in the plugin state dir, read back through its
  // `thread` verb; the settings are panel controls persisted by
  // bin/ryd-chat-state, and bin/ryd-chat reads the persisted
  // file itself, so what the controls show is what a turn uses.
  property var chatRecords: []
  property string chatMode: "ask"
  property int chatMaxTokens: 8192
  property int chatHistoryDepth: 8
  property bool chatSettingsLoaded: false
  property string chatStateOp: ""

  // Tab seats (SOM-DOC-11040). activeTab is a panel control:
  // persisted through bin/ryd-chat-state (the ui-state file) on
  // every switch and re-applied when the settings load lands.
  property string activeTab: "roster"
  readonly property var tabIds: ["roster", "cases", "chat",
                                 "updates", "state", "docs"]

  // Docs seat state (SOM-DOC-11040, DC2): the shipped docs list
  // and the selected doc's text, read on demand through
  // bin/ryd-docs — the seat holds no copy of any doc (DC4).
  property var docsList: []
  property string docsCurrent: ""
  property string docsText: ""
  property bool docsLoaded: false

  // The in-flight chat turn: the message lands in the thread
  // view at once, with a live slot the streamed reply fills
  // (the conversation panel's pattern).
  property var pendingChat: null
  property string liveChatReply: ""
  property int chatElapsed: 0

  readonly property var chatThreadModel: {
    var m = root.chatRecords.slice()
    if (pendingChat) m.push({ id: "", kind: "chat",
                              mode: root.chatMode,
                              seed: pendingChat.seed === true,
                              prompt: pendingChat.prompt,
                              reply: liveChatReply,
                              pending: true,
                              failed: pendingChat.failed === true,
                              proposal: null, ran: false,
                              runExit: null, ts: "", surface: "ryd" })
    return m
  }

  Timer {
    interval: 1000
    repeat: true
    running: root.pendingChat !== null
    onTriggered: root.chatElapsed = root.chatElapsed + 1
  }

  // Update contract state (SOM-DOC-11016): the last check result
  // (bin/ryd-update-check JSON) or null, and the apply verb's
  // verdict line after an update runs.
  property var updateInfo: null
  property bool updateChecked: false
  property string updateVerdict: ""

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
    root.refreshThread()
    root.loadChatSettings()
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

  function checkUpdates() {
    if (updateCheckProcess.running) return
    updateCheckProcess.command = [root.updateCheckPath]
    updateCheckProcess.running = true
  }

  function updatePlugin() {
    if (pluginUpdateProcess.running) return
    root.notice = "updating the plugin and re-applying the patch queue…"
    pluginUpdateProcess.command = [root.pluginUpdatePath]
    pluginUpdateProcess.running = true
  }

  // ------------------------------------------------------------
  // Chat (SOM-DOC-11017).

  function loadChatSettings() {
    if (chatSettingsLoaded || chatStateProcess.running) return
    chatStateOp = "get"
    chatStateProcess.command = [root.chatStatePath, "get"]
    chatStateProcess.running = true
  }

  function applyChatSettings(text) {
    try {
      var s = JSON.parse(String(text || ""))
      if (s.chatMode === "ask" || s.chatMode === "drive")
        root.chatMode = s.chatMode
      if (s.maxTokens) root.chatMaxTokens = s.maxTokens
      if (s.historyDepth !== undefined && s.historyDepth !== null)
        root.chatHistoryDepth = s.historyDepth
      if (s.activeTab && root.tabIds.indexOf(s.activeTab) >= 0)
        root.activeTab = s.activeTab
      root.chatSettingsLoaded = true
      root.onTabShown(root.activeTab)
    } catch (e) { /* defaults stand; the state verb is the store */ }
  }

  function saveChatSetting(key, value) {
    chatStateOp = "set"
    chatStateProcess.command = [root.chatStatePath, "set", key,
                                String(value)]
    chatStateProcess.running = true
  }

  function setChatMode(mode) {
    if (root.chatMode === mode) return
    root.chatMode = mode
    root.saveChatSetting("chatMode", mode)
  }

  // ------------------------------------------------------------
  // Tab seats + State/Docs data (SOM-DOC-11040).

  function selectTab(name) {
    if (root.tabIds.indexOf(name) < 0) return
    if (root.activeTab !== name) {
      root.activeTab = name
      root.saveChatSetting("activeTab", name)
    }
    root.onTabShown(name)
  }

  // The lazy loads a seat performs when it becomes visible:
  // State reads the update check if it has never run (ST1's
  // source is the check verb); Docs reads its list once (DC2).
  function onTabShown(name) {
    if (name === "state" && !root.updateChecked
        && !updateCheckProcess.running) root.checkUpdates()
    if (name === "docs" && !root.docsLoaded) root.loadDocsList()
  }

  function loadDocsList() {
    if (docsListProcess.running) return
    docsListProcess.command = [root.docsPath, "list"]
    docsListProcess.running = true
  }

  function loadDoc(id) {
    if (!id || docsReadProcess.running) return
    root.docsCurrent = id
    root.docsText = ""
    docsReadProcess.command = [root.docsPath, "read", id]
    docsReadProcess.running = true
  }

  function fmtBytes(v) {
    if (v === null || v === undefined) return "not read"
    var n = Number(v)
    if (n < 1024) return n + " B"
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB"
    if (n < 1024 * 1024 * 1024)
      return (n / (1024 * 1024)).toFixed(1) + " MB"
    return (n / (1024 * 1024 * 1024)).toFixed(2) + " GB"
  }

  // The C2 state vocabulary in the State tab's words.
  function stateWord(s) {
    if (s === "current") return "up to date"
    if (s === "available") return "update available"
    if (s === "ahead") return "ahead of the published build"
    return "could not check"
  }

  function refreshThread() {
    if (chatThreadProcess.running) return
    chatThreadProcess.command = [root.chatPath, "thread"]
    chatThreadProcess.running = true
  }

  function sendChat() {
    var prompt = chatComposer.text.trim()
    if (prompt === "" || chatAskProcess.running) return
    // No pre-block on this panel's probe state: that state is
    // the dashboard server on 8765, a different server from the
    // Tessera model server. If the model server is down,
    // bin/ryd-chat says so honestly into the pending slot.
    root.pendingChat = { prompt: prompt, failed: false, seed: false }
    root.liveChatReply = ""
    root.chatElapsed = 0
    chatComposer.text = ""
    chatAskProcess.command = root.chatMode === "drive"
      ? [root.chatPath, "ask", "--drive", prompt]
      : [root.chatPath, "ask", prompt]
    chatAskProcess.running = true
  }

  function startIntake() {
    if (chatAskProcess.running) return
    // Intake is a drive-mode flow (the recap is what tells the
    // model where the roster stands); the control switches the
    // mode rather than seeding into the wrong context.
    if (root.chatMode !== "drive") root.setChatMode("drive")
    root.pendingChat = { prompt: "intake — engine SKILL.md §1",
                         failed: false, seed: true }
    root.liveChatReply = ""
    root.chatElapsed = 0
    chatAskProcess.command = [root.chatPath, "seed-intake"]
    chatAskProcess.running = true
  }

  function runProposal(recordId) {
    if (!recordId || chatRunProcess.running) return
    chatRunProcess.command = [root.chatPath, "run", recordId]
    chatRunProcess.running = true
  }

  // One JSON-lines event from bin/ryd-chat: meta, delta, done,
  // error — the conversation harness's event contract.
  function onChatEvent(line) {
    var ev = null
    try { ev = JSON.parse(String(line || "")) } catch (e) { ev = null }
    if (!ev || !ev.event) return
    if (ev.event === "delta") {
      root.liveChatReply = root.liveChatReply + String(ev.text || "")
    } else if (ev.event === "done") {
      root.liveChatReply = String(ev.reply || root.liveChatReply)
      root.pendingChat = null
      root.refreshThread()
    } else if (ev.event === "error") {
      // The failure stays in the slot the reply would have
      // filled — visible, not silent; the thread file holds
      // nothing for a failed turn.
      root.liveChatReply = String(ev.message || "the chat failed")
      if (root.pendingChat) root.pendingChat.failed = true
    }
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
    id: updateCheckProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        root.updateChecked = true
        try { root.updateInfo = JSON.parse(String(text || "")) }
        catch (e) { root.updateInfo = null }
      }
    }
  }

  Process {
    id: pluginUpdateProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var out = String(text || "").trim()
        root.notice = out
        // The contract verdict is the apply verb's last line
        // ("verdict: ..."); surface it in the Updates group.
        var lines = out.split("\n")
        for (var i = lines.length - 1; i >= 0; i--) {
          if (lines[i].indexOf("verdict:") === 0) {
            root.updateVerdict = lines[i]
            break
          }
        }
        root.updateChecked = false
        root.updateInfo = null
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
    id: chatAskProcess
    running: false
    stdout: SplitParser {
      onRead: function (line) { root.onChatEvent(line) }
    }
    onRunningChanged: {
      // A process that ends without a done/error event (killed,
      // crashed) must not leave a forever-pending slot.
      if (!running && root.pendingChat && !root.pendingChat.failed
          && root.liveChatReply === "") {
        root.liveChatReply = "the chat ended without an answer — see the Tessera panel's serve log"
        root.pendingChat.failed = true
      }
    }
  }

  Process {
    id: chatThreadProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        try {
          var parsed = JSON.parse(String(text || ""))
          root.chatRecords = parsed.records || []
        } catch (e) { /* keep the last good thread */ }
      }
    }
  }

  Process {
    id: chatStateProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        if (root.chatStateOp === "get") root.applyChatSettings(text)
        root.chatStateOp = ""
      }
    }
  }

  Process {
    id: docsListProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        try {
          var parsed = JSON.parse(String(text || ""))
          root.docsList = parsed.docs || []
        } catch (e) { root.docsList = [] }
        root.docsLoaded = true
        if (root.docsList.length > 0 && root.docsCurrent === "")
          root.loadDoc(root.docsList[0].id)
        else if (root.docsList.length === 0)
          root.docsText = "the docs list could not be read — the shipped docs are README.md, docs/IMBUEMENT.md, docs/PATCHES.md and SKILL.md in the plugin tree"
      }
    }
  }

  Process {
    id: docsReadProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var t = String(text || "")
        root.docsText = t !== "" ? t
          : "this doc could not be read — it ships in the plugin tree; bin/ryd-docs names the failure on its stderr"
      }
    }
  }

  Process {
    id: chatRunProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        try {
          var result = JSON.parse(String(text || ""))
          if (result && result.ok === false && result.reason)
            root.notice = "proposal not run: " + result.reason
        } catch (e) { /* the thread reload below is the record */ }
        root.refreshThread()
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
            || updateCheckProcess.running || pluginUpdateProcess.running
            || chatAskProcess.running || chatRunProcess.running
            || docsListProcess.running || docsReadProcess.running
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

      // Tab bar (SOM-DOC-11040): the seats — Roster, Cases,
      // Chat, Updates, State, Docs. Bold marks the active tab;
      // the choice is a panel control, persisted on the switch,
      // and the panel reopens on the tab it was left on.
      RowLayout {
        Layout.fillWidth: true
        spacing: Style.space(6)

        Button {
          text: "Roster"
          font.bold: root.activeTab === "roster"
          onClicked: root.selectTab("roster")
        }

        Button {
          text: "Cases"
          font.bold: root.activeTab === "cases"
          onClicked: root.selectTab("cases")
        }

        Button {
          text: "Chat"
          font.bold: root.activeTab === "chat"
          onClicked: root.selectTab("chat")
        }

        Button {
          text: "Updates"
          font.bold: root.activeTab === "updates"
          onClicked: root.selectTab("updates")
        }

        Button {
          text: "State"
          font.bold: root.activeTab === "state"
          onClicked: root.selectTab("state")
        }

        Button {
          text: "Docs"
          font.bold: root.activeTab === "docs"
          onClicked: root.selectTab("docs")
        }

        Item { Layout.fillWidth: true }
      }

      // The graphical overview (SOM-DOC-11146): the Roster seat
      // leads with the picture — the primary's person card with
      // its intake ring and checklist, the identifier chips, and
      // the broker-coverage bar — and the text seats follow.
      // Gloss-first: each visual's first line says what it means.
      // Everything here is the probe's counts and booleans; no
      // value crosses into the panel (SOM-DOC-11017 stands).
      GroupBox {
        id: overview
        Layout.fillWidth: true
        title: "Overview"
        visible: root.activeTab === "roster"
                 && probe.state !== "missing"

        function criterion(key) {
          return probe.criteria ? !!probe.criteria[key] : false
        }

        function chipModel() {
          var order = [["name", "name"], ["alias", "aliases"],
                       ["address", "address"], ["prior_address", "prior addresses"],
                       ["city", "city"], ["phone", "phone"],
                       ["email", "email"], ["dob", "date of birth"],
                       ["keep_host", "kept hosts"], ["keep_url", "kept pages"],
                       ["other", "other"]]
          var out = []
          for (var i = 0; i < order.length; i++) {
            var n = Number(probe.identsByKind[order[i][0]] || 0)
            if (n > 0) out.push({label: order[i][1], count: n})
          }
          return out
        }

        ColumnLayout {
          anchors.fill: parent
          spacing: Style.space(10)

          // The person card: what the campaign is built on, and
          // whether it is whole. The ring is the six-criterion
          // intake list; the checklist names each piece.
          Text {
            Layout.fillWidth: true
            text: !probe.primaryPresent
              ? "No primary person yet — intake has not started, and everything downstream (the search pack, the filings, the clocks) waits on it."
              : probe.intakeComplete
                ? "Intake complete — the primary record is whole, the pack can run, and filings can be recorded."
                : "Intake in progress — " + probe.blockingMet + " of "
                  + probe.blockingTotal + " required pieces are in. The pack and the filings stay locked until the required set is complete."
            color: Color.foreground
            font.pixelSize: Style.font.body
            wrapMode: Text.Wrap
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(14)
            visible: probe.primaryPresent

            Item {
              Layout.preferredWidth: 56
              Layout.preferredHeight: 56

              Canvas {
                id: intakeRing
                anchors.fill: parent
                property real frac: probe.criteriaTotal > 0
                  ? probe.criteriaMet / probe.criteriaTotal : 0
                onFracChanged: requestPaint()
                onPaint: {
                  var ctx = getContext("2d")
                  ctx.reset()
                  var cx = width / 2, cy = height / 2, r = 24
                  ctx.beginPath()
                  ctx.arc(cx, cy, r, 0, Math.PI * 2)
                  ctx.lineWidth = 5
                  ctx.strokeStyle = Qt.darker(Color.foreground, 1.8)
                  ctx.stroke()
                  if (frac > 0) {
                    ctx.beginPath()
                    ctx.arc(cx, cy, r, -Math.PI / 2,
                            -Math.PI / 2 + Math.PI * 2 * frac)
                    ctx.lineWidth = 5
                    ctx.strokeStyle = Color.foreground
                    ctx.stroke()
                  }
                }
              }

              Text {
                anchors.centerIn: parent
                text: probe.criteriaMet + "/" + probe.criteriaTotal
                color: Color.foreground
                font.pixelSize: Style.font.caption
                font.bold: true
              }
            }

            ColumnLayout {
              Layout.fillWidth: true
              spacing: Style.space(2)

              Repeater {
                model: [
                  {key: "name", label: "Legal name", blocking: true},
                  {key: "residency", label: "Residency (country + state)", blocking: true},
                  {key: "locality", label: "Current city or address", blocking: true},
                  {key: "email", label: "A mailbox they can open", blocking: true},
                  {key: "phone", label: "Phones on listings, or none", blocking: false},
                  {key: "keep", label: "Sites to keep, or defaults", blocking: false}
                ]

                delegate: RowLayout {
                  Layout.fillWidth: true
                  spacing: Style.space(8)

                  Text {
                    text: overview.criterion(modelData.key) ? "✓"
                      : modelData.blocking ? "!" : "–"
                    color: overview.criterion(modelData.key)
                      ? Color.foreground
                      : modelData.blocking ? Color.accent
                      : Qt.darker(Color.foreground, 1.5)
                    font.pixelSize: Style.font.body
                    font.bold: modelData.blocking
                               && !overview.criterion(modelData.key)
                  }
                  Text {
                    Layout.fillWidth: true
                    text: modelData.label
                    color: Color.foreground
                    font.pixelSize: Style.font.body
                  }
                  Text {
                    text: overview.criterion(modelData.key) ? "in"
                      : modelData.blocking ? "missing" : "optional"
                    color: overview.criterion(modelData.key)
                      ? Qt.darker(Color.foreground, 1.5)
                      : modelData.blocking ? Color.accent
                      : Qt.darker(Color.foreground, 1.5)
                    font.pixelSize: Style.font.caption
                  }
                }
              }
            }
          }

          // Identifier chips: what the roster holds, by kind —
          // counts only, as everywhere in this panel.
          Flow {
            Layout.fillWidth: true
            spacing: Style.space(6)
            visible: probe.primaryPresent

            Repeater {
              model: overview.chipModel()

              delegate: Rectangle {
                width: chipText.implicitWidth + 16
                height: chipText.implicitHeight + 8
                radius: Style.cornerRadius
                color: Color.popups.background
                border.color: Qt.darker(Color.foreground, 1.8)

                Text {
                  id: chipText
                  anchors.centerIn: parent
                  text: modelData.label + " · " + modelData.count
                  color: Color.foreground
                  font.pixelSize: Style.font.caption
                }
              }
            }
          }

          // Broker coverage: how far the campaign has spread
          // across the registry, in broker units.
          Text {
            Layout.fillWidth: true
            text: probe.brokersTotal === 0
              ? "Broker coverage: the registry has not been read."
              : probe.brokersStarted === 0
                ? "Broker coverage: " + probe.brokersTotal
                  + " brokers in the registry, none with a case yet"
                  + (probe.requestsRecorded > 0
                     ? " — " + probe.requestsRecorded
                       + " statutory request"
                       + (probe.requestsRecorded === 1 ? "" : "s")
                       + " recorded."
                     : ".")
                : "Broker coverage: " + probe.brokersStarted + " of "
                  + probe.brokersTotal + " brokers have a case; "
                  + probe.brokersGone + " confirmed gone."
            color: Color.foreground
            font.pixelSize: Style.font.body
            wrapMode: Text.Wrap
          }

          Row {
            id: coverageBar
            Layout.fillWidth: true
            height: 12
            visible: probe.brokersTotal > 0

            Rectangle {
              height: parent.height
              width: parent.width * (probe.brokersTotal > 0
                     ? probe.brokersGone / probe.brokersTotal : 0)
              color: Color.foreground
            }
            Rectangle {
              height: parent.height
              width: parent.width * (probe.brokersTotal > 0
                     ? Math.max(0, probe.brokersStarted - probe.brokersGone)
                       / probe.brokersTotal : 0)
              color: Qt.darker(Color.foreground, 1.6)
            }
            Rectangle {
              height: parent.height
              width: parent.width * (probe.brokersTotal > 0
                     ? probe.brokersNotStarted / probe.brokersTotal : 0)
              color: "transparent"
              border.color: Qt.darker(Color.foreground, 1.8)
            }
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(12)
            visible: probe.brokersTotal > 0

            Text {
              text: probe.brokersGone + " gone"
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
            }
            Text {
              text: Math.max(0, probe.brokersStarted - probe.brokersGone)
                + " in progress"
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
            }
            Text {
              text: probe.brokersNotStarted + " not started"
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
            }
            Item { Layout.fillWidth: true }
          }

          // Registry writer standing (SOM-DOC-11168): the writer
          // is what accepts inbox submissions into the registry;
          // its tallies ride the coverage seat, counts only.
          Text {
            Layout.fillWidth: true
            text: probe.writerRuns === 0
              ? "Registry writer: no writer run recorded yet — "
                + "inbox submissions stand pending until it runs."
              : "Registry writer: " + probe.writerRuns
                + (probe.writerRuns === 1 ? " run" : " runs")
                + ", " + probe.writerAccepted + " accepted, "
                + probe.writerRejected + " rejected"
                + (probe.writerMirror !== null
                   ? "; mirror verified at " + probe.writerMirror
                     + " records" : "")
                + "."
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }
        }
      }

      GroupBox {
        Layout.fillWidth: true
        title: "What's next"
        visible: root.activeTab === "roster"
                 && probe.state !== "missing"

        ColumnLayout {
          anchors.fill: parent
          spacing: Style.space(8)

          // The engine's four queue groups, as counts — tiles
          // since SOM-DOC-11146 (same numbers, same labels, drawn
          // as cards). The same grouping feeds the upstream
          // dashboard, `next`, and the report; the panel adds
          // nothing and renames nothing.
          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(12)

            Rectangle {
              color: "transparent"
              border.color: Qt.darker(Color.foreground, 1.8)
              radius: Style.cornerRadius
              implicitWidth: needsYouTile.implicitWidth + 24
              implicitHeight: needsYouTile.implicitHeight + 14

              ColumnLayout {
                id: needsYouTile
                anchors.centerIn: parent
                spacing: 0
                Text {
                  Layout.alignment: Qt.AlignHCenter
                  text: String(probe.needsYou)
                  color: Color.foreground
                  font.pixelSize: Style.font.title
                  font.bold: true
                }
                Text {
                  Layout.alignment: Qt.AlignHCenter
                  text: "need you"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                }
              }
            }

            Rectangle {
              color: "transparent"
              border.color: Qt.darker(Color.foreground, 1.8)
              radius: Style.cornerRadius
              implicitWidth: waitingTile.implicitWidth + 24
              implicitHeight: waitingTile.implicitHeight + 14

              ColumnLayout {
                id: waitingTile
                anchors.centerIn: parent
                spacing: 0
                Text {
                  Layout.alignment: Qt.AlignHCenter
                  text: String(probe.waiting)
                  color: Color.foreground
                  font.pixelSize: Style.font.title
                  font.bold: true
                }
                Text {
                  Layout.alignment: Qt.AlignHCenter
                  text: "waiting"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                }
              }
            }

            Rectangle {
              color: "transparent"
              border.color: probe.overdue > 0 ? Color.accent
                : Qt.darker(Color.foreground, 1.8)
              radius: Style.cornerRadius
              implicitWidth: overdueTile.implicitWidth + 24
              implicitHeight: overdueTile.implicitHeight + 14

              ColumnLayout {
                id: overdueTile
                anchors.centerIn: parent
                spacing: 0
                Text {
                  Layout.alignment: Qt.AlignHCenter
                  text: String(probe.overdue)
                  color: probe.overdue > 0 ? Color.accent : Color.foreground
                  font.pixelSize: Style.font.title
                  font.bold: true
                }
                Text {
                  Layout.alignment: Qt.AlignHCenter
                  text: "overdue"
                  color: probe.overdue > 0 ? Color.accent
                    : Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                }
              }
            }

            Rectangle {
              color: "transparent"
              border.color: Qt.darker(Color.foreground, 1.8)
              radius: Style.cornerRadius
              implicitWidth: goneTile.implicitWidth + 24
              implicitHeight: goneTile.implicitHeight + 14

              ColumnLayout {
                id: goneTile
                anchors.centerIn: parent
                spacing: 0
                Text {
                  Layout.alignment: Qt.AlignHCenter
                  text: String(probe.gone)
                  color: Color.foreground
                  font.pixelSize: Style.font.title
                  font.bold: true
                }
                Text {
                  Layout.alignment: Qt.AlignHCenter
                  text: "gone"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                }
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
        title: "Chat with Tessera"
        visible: root.activeTab === "chat"
                 && probe.state !== "missing"

        ColumnLayout {
          anchors.fill: parent
          spacing: Style.space(8)

          // Mode is a panel control, persisted by
          // bin/ryd-chat-state. Ask keeps ryd-ask's counts-only
          // guarantee (the context adapter never reads the
          // thread in that mode); Drive adds the engine recap
          // and the thread's recent exchanges.
          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Button {
              text: "Ask — counts only"
              checkable: true
              checked: root.chatMode === "ask"
              onClicked: root.setChatMode("ask")
            }

            Button {
              text: "Drive — recap + thread"
              checkable: true
              checked: root.chatMode === "drive"
              onClicked: root.setChatMode("drive")
            }

            Button {
              text: chatAskProcess.running ? "Working…" : "Start intake"
              enabled: probe.installed && !chatAskProcess.running
              onClicked: root.startIntake()
            }
          }

          Text {
            Layout.fillWidth: true
            text: "Intake is a conversation: the local model asks one question at a time, in the engine's section 1 order. Start intake seeds it; you answer here, and each roster write arrives as a proposed command below — nothing is written until you tap Run."
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }

          ListView {
            id: chatView
            Layout.fillWidth: true
            Layout.preferredHeight: 300
            clip: true
            spacing: Style.space(10)
            model: root.chatThreadModel
            onCountChanged: positionViewAtEnd()

            delegate: ColumnLayout {
              width: ListView.view.width
              spacing: Style.space(2)

              // System notes: intake markers and command runs.
              Text {
                Layout.fillWidth: true
                visible: modelData.kind === "note"
                text: String(modelData.text || "")
                color: Qt.darker(Color.foreground, 1.4)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                visible: modelData.kind === "chat"
                text: "you — " + (modelData.seed
                  ? "intake instructions → local model"
                  : String(modelData.prompt || ""))
                color: modelData.pending ? "#C9A227" : Color.accent
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                visible: modelData.kind === "chat" && !modelData.pending
                         && !!modelData.ts
                text: String(modelData.ts || "").substring(11, 16)
                  + "  ·  " + String(modelData.mode || "")
                color: Qt.darker(Color.foreground, 1.6)
                font.pixelSize: Style.font.caption
              }

              TextEdit {
                Layout.fillWidth: true
                visible: modelData.kind === "chat"
                text: modelData.pending && String(modelData.reply || "") === ""
                  ? "asking… " + root.chatElapsed + "s — generation is the slow part on CPU; the hex is gold while it works"
                  : String(modelData.reply || "")
                readOnly: true
                selectByMouse: true
                color: modelData.failed
                  ? "#c0392b"
                  : modelData.pending
                    ? Qt.darker(Color.foreground, 1.2)
                    : Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: TextEdit.Wrap
              }

              // The typed proposal slot: {kind: engine-command,
              // text, runVerb, runnable}. Rendered only from the
              // slot — the panel never parses reply text itself.
              Rectangle {
                Layout.fillWidth: true
                visible: modelData.kind === "chat" && !!modelData.proposal
                color: "transparent"
                border.color: Qt.darker(Color.foreground, 1.8)
                radius: Style.cornerRadius
                implicitHeight: proposalCol.implicitHeight + 12

                ColumnLayout {
                  id: proposalCol
                  anchors.fill: parent
                  anchors.margins: 6
                  spacing: Style.space(4)

                  Text {
                    Layout.fillWidth: true
                    text: modelData.proposal
                      ? String(modelData.proposal.text || "") : ""
                    color: Color.foreground
                    font.family: "monospace"
                    font.pixelSize: Style.font.caption
                    wrapMode: Text.Wrap
                  }

                  RowLayout {
                    Layout.fillWidth: true
                    spacing: Style.space(8)
                    visible: !!modelData.proposal
                             && !modelData.ran

                    Button {
                      text: chatRunProcess.running ? "Running…" : "Run"
                      visible: !!modelData.proposal
                               && modelData.proposal.runnable === true
                      enabled: !chatRunProcess.running
                      onClicked: root.runProposal(modelData.id)
                    }

                    Text {
                      Layout.fillWidth: true
                      visible: !!modelData.proposal
                               && modelData.proposal.runnable !== true
                      text: "not a runnable engine command — shown as text only"
                      color: Qt.darker(Color.foreground, 1.5)
                      font.pixelSize: Style.font.caption
                      wrapMode: Text.Wrap
                    }
                  }

                  Text {
                    Layout.fillWidth: true
                    visible: !!modelData.ran
                    text: "ran — exit " + String(modelData.runExit)
                    color: Qt.darker(Color.foreground, 1.5)
                    font.pixelSize: Style.font.caption
                  }
                }
              }
            }

            Text {
              anchors.centerIn: parent
              visible: chatView.count === 0
              text: "No chat yet — ask below, or start an intake."
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.body
            }
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            // Composer: Enter sends, Shift+Enter newline.
            TextArea {
              id: chatComposer
              Layout.fillWidth: true
              Layout.preferredHeight: 56
              placeholderText: "message the local model… (Enter sends, Shift+Enter newline)"
              wrapMode: TextArea.Wrap
              color: Color.foreground
              font.pixelSize: Style.font.body
              background: Rectangle {
                color: Color.popups.background
                radius: Style.cornerRadius
                border.color: Qt.darker(Color.foreground, 1.8)
              }
              Keys.onPressed: function (event) {
                if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                    && !(event.modifiers & Qt.ShiftModifier)) {
                  event.accepted = true
                  root.sendChat()
                }
              }
            }

            Button {
              text: chatAskProcess.running ? "…" : "Send"
              enabled: !chatAskProcess.running
              onClicked: root.sendChat()
            }
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Text {
              text: "Max tokens"
              color: Color.foreground
              font.pixelSize: Style.font.body
              Layout.preferredWidth: 110
            }

            SpinBox {
              from: 256
              to: 32768
              stepSize: 256
              editable: true
              value: root.chatMaxTokens
              onValueModified: {
                root.chatMaxTokens = value
                root.saveChatSetting("maxTokens", value)
              }
            }

            Text {
              Layout.fillWidth: true
              text: "generation budget per turn — reasoning spends from the same budget"
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
              wrapMode: Text.Wrap
            }
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Text {
              text: "History depth"
              color: Color.foreground
              font.pixelSize: Style.font.body
              Layout.preferredWidth: 110
            }

            SpinBox {
              from: 0
              to: 50
              stepSize: 1
              editable: true
              value: root.chatHistoryDepth
              onValueModified: {
                root.chatHistoryDepth = value
                root.saveChatSetting("historyDepth", value)
              }
            }

            Text {
              Layout.fillWidth: true
              text: "prior exchanges the model sees in Drive mode (Ask mode never sends history)"
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
              wrapMode: Text.Wrap
            }
          }

          Text {
            Layout.fillWidth: true
            text: "Ask mode sends counts only — no names, no brokers, no identifiers enter the model's context. Drive mode adds the engine's recap (local data, local model, loopback only). Commands the model proposes run only on your tap. Nothing is ever sent from here."
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }
        }
      }

      GroupBox {
        Layout.fillWidth: true
        title: "Reminder"
        visible: root.activeTab === "cases"
                 && probe.state !== "missing"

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
        visible: root.activeTab === "cases"
                 && probe.state !== "missing"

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
        visible: root.activeTab === "updates"
                 && probe.state !== "missing"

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

      GroupBox {
        Layout.fillWidth: true
        title: "Updates"
        visible: root.activeTab === "updates"
                 && probe.state !== "missing"

        ColumnLayout {
          anchors.fill: parent
          spacing: Style.space(8)

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Button {
              text: updateCheckProcess.running ? "Checking…" : "Check for updates"
              enabled: !updateCheckProcess.running
              onClicked: root.checkUpdates()
            }

            Button {
              // Contract (SOM-DOC-11016): enabled only when the
              // roll-up state is "available" — never on ahead,
              // never on unknown.
              text: pluginUpdateProcess.running ? "Updating…" : "Update plugin"
              enabled: !pluginUpdateProcess.running
                       && !!(root.updateInfo
                             && root.updateInfo.state === "available")
              onClicked: root.updatePlugin()
            }

            Text {
              Layout.fillWidth: true
              text: {
                if (!root.updateChecked) return "Checks this plugin against its repo and the installed engine against the patch queue it ships. Nothing installs without the button."
                if (!root.updateInfo) return "Could not check — the check itself produced no answer."
                function line(name, c) {
                  if (!c || !c.state) return name + ": could not check"
                  if (c.state === "available")
                    return name + ": update available"
                  if (c.state === "current")
                    return name + ": up to date"
                  if (c.state === "ahead")
                    return name + ": this build is ahead of the published one — nothing to install"
                  return name + ": could not check — " + (c.reason || "no answer")
                }
                var p = root.updateInfo.plugin || {}
                var e = root.updateInfo.engine || {}
                var lines = []
                lines.push(line("plugin", p)
                  + (p.current ? " (" + p.current
                     + (p.latest && p.state === "available" ? " → " + p.latest : "")
                     + ")" : ""))
                var eng = line("engine", e)
                if (e.patchesTotal !== undefined && e.patchesTotal !== null)
                  eng += " — patches " + (e.patchesApplied || 0)
                    + "/" + e.patchesTotal + " applied"
                if (e.state === "available" && e.reason) eng += " — " + e.reason
                lines.push(eng)
                return lines.join("\n")
              }
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }
          }

          Text {
            Layout.fillWidth: true
            visible: root.updateVerdict !== ""
            text: root.updateVerdict
            color: Color.foreground
            font.pixelSize: Style.font.body
            wrapMode: Text.Wrap
          }

          Text {
            Layout.fillWidth: true
            text: "Update runs the whole sequence: a snapshot (kept outside the plugins folder), the pull, the engine rebuild with the patch queue re-applied, and a dashboard restart if it was running. The verdict above is the result. This is the plugin's own update; the Engine group's Update engine is a different act — it moves the engine to upstream's newest master."
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }
        }
      }

      // ---- State tab (SOM-DOC-11040; panel standard ST1–ST5).
      // Everything here renders state the panel's own verbs
      // already produce — the probe's status object and the
      // update check's JSON — shown, not re-measured.
      ColumnLayout {
        Layout.fillWidth: true
        visible: root.activeTab === "state"
        spacing: Style.space(10)

        GroupBox {
          Layout.fillWidth: true
          title: "Identity"

          ColumnLayout {
            anchors.fill: parent
            spacing: Style.space(4)

            Text {
              Layout.fillWidth: true
              text: "plugin: somacomarchy.removeyourdata"
              color: Color.foreground
              font.pixelSize: Style.font.body
            }

            // ST1: version + update state from the check verb,
            // the same JSON the Updates tab renders.
            Text {
              Layout.fillWidth: true
              text: {
                if (!root.updateChecked)
                  return "version and update state: not checked yet — the check verb reads the installed manifest against the plugin repo"
                if (!root.updateInfo)
                  return "version and update state: the check produced no answer"
                var p = root.updateInfo.plugin || {}
                var line = "plugin version " + String(p.current || "?")
                  + " — " + root.stateWord(p.state)
                if (p.state === "available" && p.latest)
                  line += " (" + String(p.current || "?")
                    + " → " + String(p.latest) + ")"
                if (p.state === "unknown" && p.reason)
                  line += " — " + String(p.reason)
                return line
              }
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }

            Text {
              Layout.fillWidth: true
              text: "engine pin " + (probe.pin !== "" ? probe.pin : "not read")
                + (probe.patchesLine !== "" ? "  ·  " + probe.patchesLine : "")
                + (root.updateChecked && root.updateInfo
                   ? "  ·  engine " + root.stateWord(
                       (root.updateInfo.engine || {}).state)
                   : "")
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }

            Text {
              Layout.fillWidth: true
              text: "Sources: the plugin check reads SoMaCoSF/omarchy-remove-your-data (this build rides branch imbuement-first-class); the engine is upstream remove-your-data at the pin, with the disclosed patch queue (docs/PATCHES.md)."
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
              wrapMode: Text.Wrap
            }

            Button {
              text: updateCheckProcess.running ? "Checking…" : "Check for updates"
              enabled: !updateCheckProcess.running
              onClicked: root.checkUpdates()
            }
          }
        }

        GroupBox {
          Layout.fillWidth: true
          title: "Health"

          ColumnLayout {
            anchors.fill: parent
            spacing: Style.space(4)

            // ST2: the probe's own fields, shown as read.
            Text {
              Layout.fillWidth: true
              text: "panel state: " + probe.state
                + (probe.error !== "" ? " — " + probe.error : "")
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }

            Text {
              Layout.fillWidth: true
              text: probe.serverUp
                ? "dashboard serve: up on 127.0.0.1:" + probe.port + " (loopback only)"
                : "dashboard serve: down on 127.0.0.1:" + probe.port + " — start it from the Cases tab"
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }

            Text {
              Layout.fillWidth: true
              text: probe.queue
                ? "workspace database: present; the probe reads it read-only"
                : "workspace database: not present yet — it exists once the engine is installed and intake has run"
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }

            Text {
              Layout.fillWidth: true
              text: "reminder timer: " + root.timerState
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }
          }
        }

        GroupBox {
          Layout.fillWidth: true
          title: "Footprint"

          ColumnLayout {
            anchors.fill: parent
            spacing: Style.space(4)

            // ST3: the probe's footprint block — stat-read
            // sizes of the state dir's named contents.
            Text {
              Layout.fillWidth: true
              text: probe.footprint
                ? "state dir: " + probe.stateDir
                : "footprint not read yet — the probe reports it with its next cycle"
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }

            Text {
              Layout.fillWidth: true
              visible: !!probe.footprint
              text: probe.footprint
                ? "workspace: " + root.fmtBytes(probe.footprint.workspace_bytes)
                  + "  ·  takedown.db: " + root.fmtBytes(probe.footprint.db_bytes)
                : ""
              color: Color.foreground
              font.pixelSize: Style.font.body
            }

            Text {
              Layout.fillWidth: true
              visible: !!probe.footprint
              text: probe.footprint
                ? "identity records: " + root.fmtBytes(probe.footprint.identity_bytes)
                  + "  ·  chat thread: " + root.fmtBytes(probe.footprint.thread_bytes)
                : ""
              color: Color.foreground
              font.pixelSize: Style.font.body
            }

            Text {
              Layout.fillWidth: true
              visible: !!probe.footprint
              text: probe.footprint
                ? "update backups: " + root.fmtBytes(probe.footprint.backups_bytes)
                  + "  ·  state total: " + root.fmtBytes(probe.footprint.total_bytes)
                : ""
              color: Color.foreground
              font.pixelSize: Style.font.body
            }

            Text {
              Layout.fillWidth: true
              text: "Backups are the update contract's snapshots — kept here in the state dir, never inside the plugins folder."
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
              wrapMode: Text.Wrap
            }
          }
        }

        GroupBox {
          Layout.fillWidth: true
          title: "Records"

          ColumnLayout {
            anchors.fill: parent
            spacing: Style.space(4)

            // ST4: counts from the probe's identity block (the
            // store's own counts — never a file scan by the
            // panel) plus the loaded chat thread's length.
            Text {
              Layout.fillWidth: true
              text: "registry records (brokers minted): " + probe.brokersMinted
              color: Color.foreground
              font.pixelSize: Style.font.body
            }

            Text {
              Layout.fillWidth: true
              text: probe.localCounts
                ? "identity chain — case " + Number(probe.localCounts.case || 0)
                  + "  ·  request " + Number(probe.localCounts.request || 0)
                  + "  ·  clock " + Number(probe.localCounts.clock || 0)
                  + "  ·  evidence " + Number(probe.localCounts.evidence || 0)
                  + "  ·  submission " + Number(probe.localCounts.submission || 0)
                  + "  ·  outcome " + Number(probe.localCounts.outcome || 0)
                : "identity chain: not read"
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }

            Text {
              Layout.fillWidth: true
              text: "chain: " + (probe.chainValid === null
                  ? "not read"
                  : probe.chainValid ? "valid" : "INVALID — the record names it; see the Docs tab")
                + (probe.chainHead !== ""
                   ? "  ·  head " + probe.chainHead.substring(0, 12) + "…"
                   : "")
              color: probe.chainValid === false ? Color.urgent : Color.foreground
              font.pixelSize: Style.font.body
            }

            Text {
              Layout.fillWidth: true
              text: "chat thread: " + root.chatRecords.length
                + " records loaded (bin/ryd-chat thread)"
              color: Color.foreground
              font.pixelSize: Style.font.body
            }
          }
        }

        GroupBox {
          Layout.fillWidth: true
          title: "Last verdicts"

          ColumnLayout {
            anchors.fill: parent
            spacing: Style.space(4)

            // ST5: the session's verdict lines, newest source
            // first; a panel with none says so.
            Text {
              Layout.fillWidth: true
              text: {
                var lines = []
                if (root.updateVerdict !== "")
                  lines.push(root.updateVerdict)
                if (root.lastRemind !== "")
                  lines.push("reminder — " + root.lastRemind)
                if (root.notice !== "")
                  lines.push("last action — " + root.notice)
                return lines.length > 0 ? lines.join("\n")
                  : "No verdicts yet this session — update runs, reminder checks, and panel actions record their outcomes here."
              }
              color: Color.foreground
              font.pixelSize: Style.font.body
              wrapMode: Text.Wrap
            }
          }
        }
      }

      // ---- Docs tab (SOM-DOC-11040; panel standard DC1–DC4).
      // The seat lists the docs the tree ships and renders the
      // selected one, read at open time through bin/ryd-docs.
      ColumnLayout {
        Layout.fillWidth: true
        visible: root.activeTab === "docs"
        spacing: Style.space(10)

        RowLayout {
          Layout.fillWidth: true
          spacing: Style.space(6)

          Repeater {
            model: root.docsList

            delegate: Button {
              text: String(modelData.title || modelData.id || "")
              font.bold: root.docsCurrent === modelData.id
              onClicked: root.loadDoc(modelData.id)
            }
          }

          Item { Layout.fillWidth: true }
        }

        Text {
          Layout.fillWidth: true
          visible: root.docsCurrent !== ""
          text: {
            for (var i = 0; i < root.docsList.length; i++)
              if (root.docsList[i].id === root.docsCurrent)
                return String(root.docsList[i].note || "")
            return ""
          }
          color: Qt.darker(Color.foreground, 1.5)
          font.pixelSize: Style.font.caption
          wrapMode: Text.Wrap
        }

        TextEdit {
          Layout.fillWidth: true
          Layout.preferredHeight: 380
          text: root.docsText
          readOnly: true
          selectByMouse: true
          color: Color.foreground
          font.family: "monospace"
          font.pixelSize: Style.font.bodySmall
          wrapMode: TextEdit.Wrap
        }

        Text {
          Layout.fillWidth: true
          text: "Plain-text rendering is the Docs seat's v1 (panel standard, DC3): the markdown source reads as written, its structure carried by its own line breaks; diagrams read as their source text. The seat reads the shipped files through bin/ryd-docs at open time — there is no panel-side copy (DC4)."
          color: Qt.darker(Color.foreground, 1.5)
          font.pixelSize: Style.font.caption
          wrapMode: Text.Wrap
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
