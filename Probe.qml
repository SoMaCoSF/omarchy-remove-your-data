// Ghost Catalog: SOM-DOC-10974 | somacomarchy.removeyourdata | SoMaCoSF
import QtQuick
import Quickshell.Io

// Shared Remove Your Data state probe for somacomarchy.removeyourdata.
//
// Runs bin/ryd-probe (this plugin's own script) on an interval and
// parses its single JSON status object. The probe contract is fixed:
//
//   {"engine":{"installed":bool,"pin":str|null,"patches_applied":int,
//              "patches_total":int},
//    "server":{"up":bool,"port":8765},
//    "queue":{"needs_you":int,"waiting":int,"overdue":int,"gone":int,
//             "open_clocks":int,"next_due":str|null},
//    "workspace":str}
//
// "intake" and "coverage" (SOM-DOC-11146) ride the same contract:
// the primary's intake criteria as booleans, identifier counts by
// kind, and broker coverage in broker units — the graphical
// Roster seat's data, still counts only.
//
// "writer" (SOM-DOC-11168) rides it too: the registry writer's
// run tallies and last verified mirror count, counts only.
//
// The probe emits counts only. No broker name, no person, no identifier
// ever crosses into QML: the panel renders the state of the removal
// campaign, never its contents. A field the probe could not read stays
// null here and the surfaces say so.
//
// Path seam (UNVERIFIED in the real shell): the script path is derived
// from this file's own URL via Qt.resolvedUrl, the same pattern the
// tessera plugin uses; the Omarchy plugin loader's base URL for
// third-party entry points has not been exercised on hardware yet.
Item {
  id: root
  visible: false

  property int intervalSec: 60

  // Parsed probe output; null until the first probe lands.
  property var status: null
  // "unknown" | "missing" | "stopped" | "serving"
  property string state: "unknown"
  property string error: ""

  readonly property string pluginDir: {
    var url = String(Qt.resolvedUrl("."))
    return url.replace(/^file:\/\//, "")
  }
  readonly property string probePath: pluginDir + "bin/ryd-probe"

  Process {
    id: probeProcess
    running: false
    command: [root.probePath]

    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.apply(text)
    }
  }

  Timer {
    interval: Math.max(15, root.intervalSec) * 1000
    running: true
    repeat: true
    onTriggered: root.refresh()
  }

  Component.onCompleted: refresh()

  function refresh() {
    if (!probeProcess.running) probeProcess.running = true
  }

  function apply(output) {
    var parsed = null
    try {
      parsed = JSON.parse(String(output || ""))
    } catch (e) {
      parsed = null
    }
    if (!parsed || typeof parsed !== "object") {
      root.error = "probe returned no readable status"
      root.state = "unknown"
      return
    }
    root.status = parsed
    root.error = parsed.error || ""
    if (!parsed.engine || !parsed.engine.installed) {
      root.state = "missing"
    } else if (parsed.server && parsed.server.up) {
      root.state = "serving"
    } else {
      root.state = "stopped"
    }
  }

  // Convenience views over the raw status, used by both surfaces.
  readonly property var engine: status && status.engine ? status.engine : null
  readonly property bool installed: !!(engine && engine.installed)
  readonly property string pin: engine && engine.pin ? String(engine.pin) : ""
  readonly property string pinShort: pin !== "" ? pin.substring(0, 7) : ""
  readonly property int patchesApplied: engine ? Number(engine.patches_applied || 0) : 0
  readonly property int patchesTotal: engine ? Number(engine.patches_total || 0) : 0
  readonly property string patchesLine: engine
    ? "patches " + patchesApplied + "/" + patchesTotal : ""

  readonly property var server: status && status.server ? status.server : null
  readonly property bool serverUp: !!(server && server.up)
  readonly property int port: server && server.port ? Number(server.port) : 8765

  readonly property var queue: status && status.queue ? status.queue : null
  readonly property int needsYou: queue ? Number(queue.needs_you || 0) : 0
  readonly property int waiting: queue ? Number(queue.waiting || 0) : 0
  readonly property int overdue: queue ? Number(queue.overdue || 0) : 0
  readonly property int gone: queue ? Number(queue.gone || 0) : 0
  readonly property int openClocks: queue ? Number(queue.open_clocks || 0) : 0
  readonly property string nextDue: queue && queue.next_due
    ? String(queue.next_due) : ""

  readonly property string workspace: status && status.workspace
    ? String(status.workspace) : ""

  // Identity views (the probe's identity block; counts only, the
  // one hash is the local chain head). Used by the State tab
  // (SOM-DOC-11040, panel standard ST4).
  readonly property var identity: status && status.identity
    ? status.identity : null
  readonly property int brokersMinted: identity
    ? Number(identity.brokers_minted || 0) : 0
  readonly property var localCounts: identity && identity.local
    ? identity.local : null
  readonly property string chainHead: identity && identity.chain_head
    ? String(identity.chain_head) : ""
  // true | false | null (null = not read); kept as var on purpose.
  readonly property var chainValid: identity
    ? identity.chain_valid : null

  // Intake views (SOM-DOC-11146): the primary's intake standing
  // as booleans and counts — the graphical Roster seat's person
  // card reads exactly these. criteria is the engine's six-item
  // checked list as {name, residency, locality, email, phone,
  // keep} booleans, or null when no primary exists.
  readonly property var intake: status && status.intake
    ? status.intake : null
  readonly property bool primaryPresent: !!(intake && intake.primary_present)
  readonly property bool intakeComplete: !!(intake && intake.intake_complete)
  readonly property int peopleCount: intake
    ? Number(intake.people || 0) : 0
  readonly property int identifiersTotal: intake
    ? Number(intake.identifiers_total || 0) : 0
  readonly property var identsByKind: intake && intake.identifiers_by_kind
    ? intake.identifiers_by_kind : ({})
  readonly property var criteria: intake && intake.criteria
    ? intake.criteria : null
  readonly property int criteriaMet: intake
    ? Number(intake.criteria_met || 0) : 0
  readonly property int criteriaTotal: intake
    ? Number(intake.criteria_total || 6) : 6
  readonly property int blockingMet: intake
    ? Number(intake.blocking_met || 0) : 0
  readonly property int blockingTotal: intake
    ? Number(intake.blocking_total || 4) : 4

  // Coverage views (SOM-DOC-11146): the campaign's spread across
  // the minted broker registry, in broker units.
  readonly property var coverage: status && status.coverage
    ? status.coverage : null
  readonly property int brokersTotal: coverage
    ? Number(coverage.brokers_total || 0) : 0
  readonly property int brokersStarted: coverage
    ? Number(coverage.brokers_started || 0) : 0
  readonly property int brokersGone: coverage
    ? Number(coverage.brokers_gone || 0) : 0
  readonly property int brokersNotStarted: coverage
    ? Number(coverage.brokers_not_started || 0) : 0
  readonly property int requestsRecorded: coverage
    ? Number(coverage.requests_recorded || 0) : 0

  // Writer views (SOM-DOC-11168): the registry writer's standing —
  // runs, all-time accept/reject tallies, and the mirror count the
  // last run verified. Counts and a timestamp only, like everything
  // the probe carries; a field the probe could not read stays null.
  readonly property var writer: status && status.writer
    ? status.writer : null
  readonly property int writerRuns: writer
    ? Number(writer.runs || 0) : 0
  readonly property int writerAccepted: writer
    ? Number(writer.accepted_total || 0) : 0
  readonly property int writerRejected: writer
    ? Number(writer.rejected_total || 0) : 0
  readonly property string writerLastRun: writer && writer.last_run
    ? String(writer.last_run) : ""
  readonly property var writerMirror: writer
    && writer.mirror_records !== null
    && writer.mirror_records !== undefined
    ? Number(writer.mirror_records) : null

  // Footprint views (SOM-DOC-11040, panel standard ST3): the
  // state dir and the byte sizes of its named contents; a size
  // the probe could not read stays null and the tab says so.
  readonly property var footprint: status && status.footprint
    ? status.footprint : null
  readonly property string stateDir: footprint && footprint.state_dir
    ? String(footprint.state_dir) : ""

  // The alert state: a clock past its legal date, or a case waiting on
  // the person. This is the only state gold marks anywhere in the
  // plugin (estate rule: gold means live/active, here: act now).
  readonly property bool alert: installed && (overdue > 0 || needsYou > 0)

  // KPI strip: the facts in one line, counts only, and a stopped
  // dashboard never reads as live in it.
  readonly property string kpiLine: {
    if (!status) return ""
    var bits = []
    if (!installed) bits.push("engine missing")
    else bits.push("engine " + (pinShort !== "" ? pinShort : "?")
                   + " · " + patchesLine)
    if (!installed) bits.push("dashboard -")
    else if (serverUp) bits.push("dashboard UP :" + port)
    else bits.push("dashboard DOWN")
    if (queue) {
      bits.push(needsYou + " need you")
      bits.push(waiting + " waiting")
      bits.push(overdue + " overdue")
      bits.push(gone + " gone")
      if (nextDue !== "") bits.push("next due " + nextDue)
    }
    return bits.join("  ·  ")
  }
}
