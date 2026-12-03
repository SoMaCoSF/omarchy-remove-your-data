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
                  queue=16, receipt=None, raw_url=None, branch=None):
        man = {"id": "somacomarchy.removeyourdata",
               "version": installed}
        if branch:
            man["branch"] = branch
        write(self.plugin / "manifest.json", json.dumps(man))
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

    def test_declared_branch_stated_in_verdict(self):
        # v0.5.2: the branch the check graded is data in the
        # verdict, read from the manifest's branch field; a
        # manifest with no field grades master (the old path).
        r = self.run_check(branch="imbuement-first-class",
                           receipt=self.landed_receipt())
        self.assertEqual(r["plugin"]["branch"],
                         "imbuement-first-class")
        self.assertEqual(r["components"][0]["upstream"]["branch"],
                         "imbuement-first-class")
        r = self.run_check(receipt=self.landed_receipt())
        self.assertEqual(r["plugin"]["branch"], "master")


class CheckBranchCase(unittest.TestCase):
    """The ls-remote fallback grades the DECLARED branch
    (v0.5.2). Fixture remote: master stays at the old commit;
    the declared branch carries a newer one. An installed
    checkout on the declared branch, one commit behind, must
    grade available — grading master would grade current,
    which is exactly the refusal the founder hit."""

    BRANCH = "imbuement-first-class"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-check-branch-"))
        self.state = self.tmp / "state"
        self.bare = self.tmp / "remote.git"
        git("init", "-q", "--bare", "-b", "master", str(self.bare))
        work = self.tmp / "work"
        git("clone", "-q", str(self.bare), str(work))
        write(work / "manifest.json",
              json.dumps({"id": "somacomarchy.removeyourdata",
                          "version": "0.4.0",
                          "branch": self.BRANCH}))
        git("add", "-A", cwd=work)
        git("commit", "-qm", "v0.4.0 on master", cwd=work)
        git("push", "-q", "origin", "master", cwd=work)
        git("checkout", "-qb", self.BRANCH, cwd=work)
        write(work / "manifest.json",
              json.dumps({"id": "somacomarchy.removeyourdata",
                          "version": "0.5.2",
                          "branch": self.BRANCH}))
        git("add", "-A", cwd=work)
        git("commit", "-qm", "v0.5.2 on the branch", cwd=work)
        git("push", "-q", "origin", self.BRANCH, cwd=work)
        # Installed copy: a checkout on the declared branch,
        # reset to the master commit (the newer branch commit
        # is fetched, so ancestry can be graded).
        self.plugin = self.tmp / "plugin"
        git("clone", "-q", str(self.bare), str(self.plugin))
        git("checkout", "-q", self.BRANCH, cwd=self.plugin)
        master_head = subprocess.run(
            ["git", "rev-parse", "master"],
            cwd=self.plugin, capture_output=True, text=True,
            check=True).stdout.strip()
        git("reset", "-q", "--hard", master_head, cwd=self.plugin)
        write(self.plugin / "bin" / "ryd-update-check",
              CHECK_SRC.read_text(), 0o755)
        write(self.plugin / "bin" / "ryd-install",
              '#!/bin/bash\npin="%s"\n' % PIN)
        write(self.plugin / "manifest.json",
              json.dumps({"id": "somacomarchy.removeyourdata",
                          "version": "0.5.0",
                          "branch": self.BRANCH}))
        receipt = (self.state / "omarchy" / "remove-your-data"
                   / "install-receipt.json")
        write(receipt, json.dumps(CheckCase.landed_receipt()))

    def test_fallback_grades_the_declared_branch(self):
        env = dict(os.environ)
        env["XDG_STATE_HOME"] = str(self.state)
        # Force the fallback: the raw manifest fetch fails.
        env["RYD_PLUGIN_RAW_URL"] = "file:///nonexistent-manifest"
        out = subprocess.run(
            [str(self.plugin / "bin" / "ryd-update-check")],
            capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        r = json.loads(out.stdout)
        self.assertEqual(r["plugin"]["source"], "ls-remote")
        self.assertEqual(r["plugin"]["branch"], self.BRANCH)
        self.assertEqual(r["plugin"]["state"], "available",
                         json.dumps(r["plugin"], indent=2))
        self.assertTrue(r["plugin"]["updateAvailable"])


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

    def populate(self, plugin, version, patches, branch=None):
        man = {"id": "somacomarchy.removeyourdata",
               "version": version}
        if branch:
            man["branch"] = branch
        write(plugin / "manifest.json", json.dumps(man))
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


class ApplyBranchCase(unittest.TestCase):
    """The apply verb on a branch-tracking install (v0.5.2):
    the manifest declares the branch, the checkout is on it,
    and the update fast-forwards THAT branch — master, which
    carries an older line, is never the source. A checkout on
    an undeclared branch refuses at step check. (Standalone,
    not an ApplyCase subclass: the inherited master-flow
    fixtures would fight the branch gate.)"""

    BRANCH = "imbuement-first-class"

    populate = ApplyCase.populate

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

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-apply-branch-"))
        self.state = self.tmp / "state"
        self.bare = self.tmp / "remote.git"
        git("init", "-q", "--bare", "-b", "master", str(self.bare))
        self.plugin = self.tmp / "plugin"
        git("clone", "-q", str(self.bare), str(self.plugin))
        # master carries the old line and never advances.
        self.populate(self.plugin, version="0.4.0", patches=1,
                      branch=self.BRANCH)
        git("add", "-A", cwd=self.plugin)
        git("commit", "-qm", "v0.4.0 on master", cwd=self.plugin)
        git("push", "-q", "origin", "master", cwd=self.plugin)
        # The installed copy lives on the declared branch.
        git("checkout", "-qb", self.BRANCH, cwd=self.plugin)
        self.populate(self.plugin, version="0.5.0", patches=1,
                      branch=self.BRANCH)
        git("add", "-A", cwd=self.plugin)
        git("commit", "-qm", "v0.5.0 on the branch",
            cwd=self.plugin)
        git("push", "-q", "origin", self.BRANCH, cwd=self.plugin)

    def advance_branch(self, version="0.6.0", patches=2):
        other = self.tmp / "other"
        git("clone", "-q", "-b", self.BRANCH, str(self.bare),
            str(other))
        self.populate(other, version=version, patches=patches,
                      branch=self.BRANCH)
        git("add", "-A", cwd=other)
        git("commit", "-qm", "v%s on the branch" % version,
            cwd=other)
        git("push", "-q", "origin", self.BRANCH, cwd=other)

    def test_declared_branch_update_lands(self):
        self.advance_branch()
        out = self.run_apply()
        v = self.verdict_of(out)
        self.assertIn("plugin 0.5.0 -> 0.6.0", v)
        self.assertIn("patches 0/1 -> 2/2", v)
        branch = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=self.plugin, capture_output=True, text=True,
            check=True).stdout.strip()
        self.assertEqual(branch, self.BRANCH)

    def test_undeclared_branch_checkout_refuses(self):
        self.advance_branch()
        git("checkout", "-q", "master", cwd=self.plugin)
        out = self.run_apply()
        v = self.verdict_of(out)
        self.assertTrue(
            v.startswith("verdict: failed at step check"), v)
        self.assertIn("undeclared branch", v)
        self.assertIn(self.BRANCH, v)
        # Nothing moved: still the master line's version, and
        # the gate fired before any snapshot was taken.
        man = json.loads(
            (self.plugin / "manifest.json").read_text())
        self.assertEqual(man["version"], "0.4.0")
        backups = (self.state / "omarchy" / "remove-your-data"
                   / "backups")
        self.assertFalse(backups.exists()
                         and any(backups.iterdir()))


if __name__ == "__main__":
    unittest.main()
