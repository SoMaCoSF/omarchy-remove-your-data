#!/usr/bin/env python3
# Ghost Catalog: SOM-DOC-11016 | somacomarchy.removeyourdata | SoMaCoSF
"""Tests for the update contract verbs (SOM-DOC-11016):
bin/ryd-update-check (typed states) and bin/ryd-plugin-update
(the apply verb: snapshot -> fetch -> install -> verdict).

Run: python3 -m unittest discover -s tests -v   (from the plugin root)

Black-box, synthetic fixtures only: the check runs against fixture
plugin dirs with file:// manifest overrides and a throwaway
XDG_STATE_HOME; the apply runs against a local bare git remote with
fake ryd-install / ryd-serve verbs. No network, no real state dir.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK_SRC = ROOT / "bin" / "ryd-update-check"
APPLY_SRC = ROOT / "bin" / "ryd-plugin-update"
PIN = "e5d69b239b13b1802d8812d37926b46a3cea90de"
OTHER_PIN = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"


def write(path, text, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(mode)


def git(*args, cwd=None):
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                    *args], check=True, cwd=cwd,
                   capture_output=True, text=True)


class CheckCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-update-check-"))
        self.plugin = self.tmp / "plugin"
        write(self.plugin / "bin" / "ryd-update-check",
              CHECK_SRC.read_text(), 0o755)
        write(self.plugin / "bin" / "ryd-install",
              '#!/bin/bash\npin="%s"\n' % PIN)
        self.state = self.tmp / "state"
        self.receipt = (self.state / "omarchy" / "remove-your-data"
                        / "install-receipt.json")
        self.upstream = self.tmp / "upstream-manifest.json"

    def run_check(self, installed="0.5.0", upstream="0.5.0",
                  queue=16, receipt=None, raw_url=None):
        write(self.plugin / "manifest.json",
              json.dumps({"id": "somacomarchy.removeyourdata",
                          "version": installed}))
        for i in range(queue):
            write(self.plugin / "patches" / ("%03d-fixture.patch" % i),
                  "fixture\n")
        write(self.upstream, json.dumps({"version": upstream}))
        if receipt is not None:
            write(self.receipt, json.dumps(receipt))
        elif self.receipt.exists():
            self.receipt.unlink()
        env = dict(os.environ)
        env["XDG_STATE_HOME"] = str(self.state)
        env["RYD_PLUGIN_RAW_URL"] = raw_url or ("file://" + str(self.upstream))
        out = subprocess.run([str(self.plugin / "bin" / "ryd-update-check")],
                             capture_output=True, text=True, env=env,
                             timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    @staticmethod
    def landed_receipt(applied=10, dropped=6, pin=PIN):
        return {"pin": pin,
                "patches_applied": ["#%d" % i for i in range(applied)],
                "patches_dropped": ["#%d" % i for i in range(dropped)]}

    def test_current(self):
        r = self.run_check(receipt=self.landed_receipt())
        self.assertEqual(r["plugin"]["state"], "current")
        self.assertEqual(r["engine"]["state"], "current")
        self.assertEqual(r["state"], "current")
        self.assertFalse(r["plugin"]["updateAvailable"])

    def test_plugin_available(self):
        r = self.run_check(upstream="0.6.0", receipt=self.landed_receipt())
        self.assertEqual(r["plugin"]["state"], "available")
        self.assertTrue(r["plugin"]["updateAvailable"])
        self.assertEqual(r["state"], "available")

    def test_plugin_ahead_is_not_an_update_offer(self):
        # The contract regression (string != in the old Tessera
        # checker): a local build ahead of published is a fact.
        r = self.run_check(installed="0.5.0", upstream="0.4.0",
                           receipt=self.landed_receipt())
        self.assertEqual(r["plugin"]["state"], "ahead")
        self.assertFalse(r["plugin"]["updateAvailable"])

    def test_plugin_unknown_offline(self):
        r = self.run_check(raw_url="file:///nonexistent-manifest",
                           receipt=self.landed_receipt())
        self.assertEqual(r["plugin"]["state"], "unknown")
        self.assertTrue(r["plugin"]["reason"])
        self.assertFalse(r["plugin"]["checked"])

    def test_engine_queue_not_landed_is_available(self):
        # The founder's pulled-but-not-reinstalled state: receipt
        # accounts for 16, the queue on disk holds 17.
        r = self.run_check(queue=17, receipt=self.landed_receipt())
        e = r["engine"]
        self.assertEqual(e["state"], "available")
        self.assertEqual(e["patchesApplied"], 10)
        self.assertEqual(e["patchesDropped"], 6)
        self.assertEqual(e["patchesTotal"], 17)
        self.assertIn("not fully landed", e["reason"])
        self.assertEqual(r["state"], "available")

    def test_engine_pin_differs_is_available(self):
        r = self.run_check(receipt=self.landed_receipt(pin=OTHER_PIN))
        self.assertEqual(r["engine"]["state"], "available")

    def test_engine_not_installed_is_unknown(self):
        r = self.run_check(receipt=None)
        self.assertEqual(r["engine"]["state"], "unknown")
        self.assertIn("not installed", r["engine"]["reason"])


FAKE_INSTALL = """#!/bin/bash
# Fixture ryd-install: writes a receipt accounting for every patch
# file in the queue, at the pin below.
pin="%s"
here="$(cd "$(dirname "$0")" && pwd)"
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/omarchy/remove-your-data"
mkdir -p "$state_dir"
python3 - "$state_dir/install-receipt.json" "$here/../patches" <<'PYEOF'
import glob, json, os, sys
queue = sorted(glob.glob(os.path.join(sys.argv[2], "*.patch")))
data = {"pin": "%s",
        "patches_applied": [os.path.basename(p) for p in queue],
        "patches_dropped": []}
with open(sys.argv[1], "w") as f:
    json.dump(data, f)
PYEOF
exit 0
""" % (PIN, PIN)

FAKE_SERVE = """#!/bin/bash
case "${1:-}" in
  status) echo "down (not running)" ;;
  start) echo "ryd-serve: started" ;;
  stop) echo "ryd-serve: not running" ;;
esac
exit 0
"""


class ApplyCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-plugin-update-"))
        self.state = self.tmp / "state"
        self.bare = self.tmp / "remote.git"
        git("init", "-q", "--bare", "-b", "master", str(self.bare))
        self.plugin = self.tmp / "plugin"
        git("clone", "-q", str(self.bare), str(self.plugin))
        self.populate(self.plugin, version="0.5.0", patches=1)
        git("add", "-A", cwd=self.plugin)
        git("commit", "-qm", "v0.5.0", cwd=self.plugin)
        git("push", "-q", "origin", "master", cwd=self.plugin)

    def populate(self, plugin, version, patches):
        write(plugin / "manifest.json",
              json.dumps({"id": "somacomarchy.removeyourdata",
                          "version": version}))
        write(plugin / "bin" / "ryd-plugin-update",
              APPLY_SRC.read_text(), 0o755)
        write(plugin / "bin" / "ryd-install", FAKE_INSTALL, 0o755)
        write(plugin / "bin" / "ryd-serve", FAKE_SERVE, 0o755)
        for i in range(patches):
            write(plugin / "patches" / ("%03d-fixture.patch" % i),
                  "fixture\n")

    def run_apply(self):
        env = dict(os.environ)
        env["XDG_STATE_HOME"] = str(self.state)
        env["PATH"] = "/usr/bin:/bin"
        out = subprocess.run([str(self.plugin / "bin" / "ryd-plugin-update")],
                             capture_output=True, text=True, env=env,
                             timeout=120)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def verdict_of(self, stdout):
        lines = [l for l in stdout.splitlines() if l.startswith("verdict:")]
        self.assertEqual(len(lines), 1, stdout)
        self.assertEqual(stdout.strip().splitlines()[-1], lines[0])
        return lines[0]

    def test_update_lands_plugin_and_queue(self):
        other = self.tmp / "other"
        git("clone", "-q", str(self.bare), str(other))
        self.populate(other, version="0.6.0", patches=2)
        git("add", "-A", cwd=other)
        git("commit", "-qm", "v0.6.0", cwd=other)
        git("push", "-q", "origin", "master", cwd=other)

        out = self.run_apply()
        v = self.verdict_of(out)
        self.assertIn("plugin 0.5.0 -> 0.6.0", v)
        self.assertIn("patches 0/1 -> 2/2", v)
        # Snapshot lives in the state dir, never in a plugins dir.
        backups = list((self.state / "omarchy" / "remove-your-data"
                        / "backups").iterdir())
        self.assertEqual(len(backups), 1)
        self.assertEqual(
            json.loads((backups[0] / "manifest.json").read_text())["version"],
            "0.5.0")
        # The queue actually landed: the receipt accounts for both.
        receipt = json.loads((self.state / "omarchy" / "remove-your-data"
                              / "install-receipt.json").read_text())
        self.assertEqual(len(receipt["patches_applied"]), 2)

    def test_already_current(self):
        receipt = {"pin": PIN,
                   "patches_applied": ["000-fixture.patch"],
                   "patches_dropped": []}
        write(self.state / "omarchy" / "remove-your-data"
              / "install-receipt.json", json.dumps(receipt))
        out = self.run_apply()
        self.assertEqual(self.verdict_of(out),
                         "verdict: already current (0.5.0; patches 1/1)")

    def test_failed_at_fetch(self):
        git("remote", "set-url", "origin", str(self.tmp / "gone.git"),
            cwd=self.plugin)
        out = self.run_apply()
        v = self.verdict_of(out)
        self.assertTrue(v.startswith("verdict: failed at step fetch"), v)


if __name__ == "__main__":
    unittest.main()
