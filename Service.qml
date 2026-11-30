// Ghost Catalog: SOM-DOC-10974 | somacomarchy.removeyourdata | SoMaCoSF
import QtQuick
import Quickshell.Io

// somacomarchy.removeyourdata service: the headless owner of Remove Your Data state.
//
// Mounted at startup (manifest keepLoaded: true). It keeps the probe
// warm so the bar widget and panel read fresh counts, and it owns the
// start/stop lifecycle of the dashboard server via bin/ryd-serve.
// It starts nothing on its own: the dashboard serves only from an
// explicit panel action, never at login. The reminder cadence is a
// systemd user timer installed by bin/ryd-install, not something
// this service runs; upstream remove-your-data has no daemon by
// design, and the host supplies the cadence (docs/DESIGN.md).
//
// Settings arrive through the injected `settings` property (the bar
// widget's manifest defaults/schema carry the same keys).
Item {
  id: root
  visible: false

  property var settings: ({})

  readonly property int refreshIntervalSec: settings && settings.refreshIntervalSec
    ? Number(settings.refreshIntervalSec) : 60

  readonly property string pluginDir: {
    var url = String(Qt.resolvedUrl("."))
    return url.replace(/^file:\/\//, "")
  }
  readonly property string servePath: pluginDir + "bin/ryd-serve"

  Probe {
    id: probe
    intervalSec: root.refreshIntervalSec
  }

  // State mirrors, for anything the host lets look this service up.
  readonly property var status: probe.status
  readonly property string state: probe.state
  readonly property bool alert: probe.alert
  readonly property int port: probe.port

  Process {
    id: lifecycleProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: probe.refresh()
    }
  }

  function startServer() {
    if (lifecycleProcess.running) return
    lifecycleProcess.command = [servePath, "start"]
    lifecycleProcess.running = true
  }

  function stopServer() {
    if (lifecycleProcess.running) return
    lifecycleProcess.command = [servePath, "stop"]
    lifecycleProcess.running = true
  }

  function refresh() {
    probe.refresh()
  }
}
