#!/usr/bin/env python3
# Ghost Catalog: SOM-DOC-11145 | somacomarchy.removeyourdata | SoMaCoSF
"""Tests for bin/ryd-intake (SOM-DOC-11145): the terminal intake
verb that wraps the engine's add-primary / add-ident /
intake-complete (patch 180) with the ryd-next guard + log pattern.

Run: python3 -m unittest discover -s tests -v   (from the plugin root)

Black-box, synthetic fixtures only: a stub engine records the argv
it was called with; a throwaway XDG_STATE_HOME holds the workspace
marker and the intake log. No network, no real state dir, and the
fixture identifier value must never reach the log.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERB_SRC = ROOT / "bin" / "ryd-intake"
SECRET_VALUE = "fixture-person@example.invalid"

STUB_ENGINE = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["STUB_ARGV_FILE"], "w") as f:
    json.dump(sys.argv[1:], f)
print("stub-out")
sys.exit(int(os.environ.get("STUB_RC", "0")))
"""


def write(path, text, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(mode)


class IntakeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-intake-"))
        self.verb = self.tmp / "ryd-intake"
        write(self.verb, VERB_SRC.read_text(), 0o755)
        self.state = self.tmp / "state"
        self.base = self.state / "omarchy" / "remove-your-data"
        self.argv_file = self.tmp / "argv.json"

    def install_stub_engine(self, with_workspace=True):
        write(self.base / "engine" / "scripts" / "ryd.py", STUB_ENGINE, 0o755)
        if with_workspace:
            write(self.base / "workspace" / "takedown.db", "")

    def run_verb(self, *args, rc="0"):
        env = dict(os.environ)
        env["XDG_STATE_HOME"] = str(self.state)
        env["STUB_ARGV_FILE"] = str(self.argv_file)
        env["STUB_RC"] = rc
        return subprocess.run([str(self.verb), *args],
                              capture_output=True, text=True, env=env,
                              timeout=30)

    def argv(self):
        return json.loads(self.argv_file.read_text())

    def log_text(self):
        log = self.base / "logs" / "intake.log"
        return log.read_text() if log.exists() else ""

    def test_engine_missing_refuses(self):
        out = self.run_verb("primary", "--name", "Fixture Person")
        self.assertEqual(out.returncode, 1)
        self.assertIn("ryd-install", out.stderr)

    def test_workspace_missing_refuses(self):
        self.install_stub_engine(with_workspace=False)
        out = self.run_verb("readiness")
        self.assertEqual(out.returncode, 1)
        self.assertIn("no workspace", out.stderr)

    def test_unknown_subcommand_is_usage(self):
        self.install_stub_engine()
        out = self.run_verb("frobnicate")
        self.assertEqual(out.returncode, 2)
        self.assertIn("usage:", out.stderr)

    def test_primary_maps_to_add_primary(self):
        self.install_stub_engine()
        out = self.run_verb("primary", "--name", "Fixture Person",
                            "--region", "CA")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.argv()[:1], ["add-primary"])
        self.assertIn("--workspace", self.argv())
        self.assertIn("--region", self.argv())
        self.assertIn("primary rc=0", self.log_text())

    def test_ident_maps_and_logs_kind_never_value(self):
        self.install_stub_engine()
        out = self.run_verb("ident", "--person-id", "1", "--kind", "email",
                            "--value", SECRET_VALUE)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.argv()[:1], ["add-ident"])
        self.assertIn(SECRET_VALUE, self.argv())  # the engine receives it
        log = self.log_text()
        self.assertIn("kind=email", log)
        self.assertNotIn(SECRET_VALUE, log)       # the log never does

    def test_complete_and_readiness_mapping(self):
        self.install_stub_engine()
        out = self.run_verb("complete")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.argv(), ["intake-complete", "--workspace",
                                       str(self.base / "workspace")])
        out = self.run_verb("readiness")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.argv()[:2], ["intake-complete", "--check"])

    def test_engine_failure_propagates(self):
        self.install_stub_engine()
        out = self.run_verb("complete", rc="1")
        self.assertEqual(out.returncode, 1)
        self.assertIn("complete rc=1", self.log_text())


if __name__ == "__main__":
    unittest.main()
