#!/usr/bin/env python3
# Ghost Catalog: SOM-DOC-11168 | somacomarchy.removeyourdata | SoMaCoSF
"""Tests for bin/ryd-writer (SOM-DOC-11168): the registry writer.

Run: python3 -m unittest discover -s tests -v   (from the plugin root)

Black-box, synthetic fixtures only: a throwaway registry dir holds a
two-record chain minted through the substrate store, and a JSON
fixture state stands in for Supabase (the writer's --transport-file
seam, the ryd-sync --mirror-file precedent). No network, no real
registry, no real inbox. The production validation / mint / append
code path is what runs; only the transport is a fixture.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERB = ROOT / "bin" / "ryd-writer"

sys.path.insert(0, str(Path.home() / "workspace" / "substrate"))
import substrate as S  # noqa: E402

LANE = {
    "id": "ryd-broker",
    "type": "0x520",
    "type_name": "RYD broker (registry entity)",
    "ns": {"fold": "canonical", "kind": "fnv1a12", "label": "ryd:broker"},
    "tail": "sha256-low42",
    "status": "PROVISIONAL",
}


def seed_record(records_path, slug, name):
    content = {"kind": "broker", "slug": slug, "name": name,
               "status": "untested", "optout_url": "",
               "source": "fixture seed (SOM-DOC-11168 tests)"}
    record = dict(content)
    record.update({
        "uuid": S.mint(LANE, ts_field=1700000000,
                       fractal=S.fractal_pack(0, 0, 0), content=content),
        "lane": "ryd-broker", "provisional": True,
        "source_pin": "fixture-seed"})
    line = S.append(str(records_path), record)
    return json.loads(line)


def submission(sid, slug, payload, kind="broker", evidence=None):
    return {"id": sid, "submitted_at": "2026-12-08T00:00:00Z",
            "kind": kind, "slug": slug, "payload": payload,
            "evidence": evidence or {"note": "synthetic fixture"},
            "status": "pending", "review": None}


class WriterCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-writer-"))
        self.registry = self.tmp / "registry"
        self.registry.mkdir(parents=True)
        self.records = self.registry / "records.jsonl"
        self.seed1 = seed_record(self.records, "seed-broker-one",
                                 "Seed Broker One")
        self.seed2 = seed_record(self.records, "seed-broker-two",
                                 "Seed Broker Two")
        (self.registry / "MANIFEST.json").write_text(json.dumps({
            "registry": "ryd-broker", "records": 2,
            "head_hash": self.seed2["hash"]}) + "\n")
        self.state_path = self.tmp / "transport.json"

    def write_state(self, submissions):
        state = {"submissions": submissions, "registry_records": [
            {"seq": i + 1, "uuid": r["uuid"], "prev_hash": r["prev"],
             "hash": r["hash"], "record": r}
            for i, r in enumerate([self.seed1, self.seed2])]}
        self.state_path.write_text(json.dumps(state, indent=1) + "\n")

    def read_state(self):
        return json.loads(self.state_path.read_text())

    def run_writer(self, *extra):
        return subprocess.run(
            [str(VERB), "--registry-dir", str(self.registry),
             "--transport-file", str(self.state_path), *extra],
            capture_output=True, text=True)

    def chain(self):
        return [json.loads(ln) for ln in
                self.records.read_text().splitlines() if ln.strip()]

    def log_events(self):
        p = self.registry / "writer-log.jsonl"
        if not p.exists():
            return []
        return [json.loads(ln) for ln in
                p.read_text().splitlines() if ln.strip()]

    def fixture_submissions(self):
        return [
            submission("sub-valid", "fixture-valid-broker", {
                "name": "Fixture Valid Broker",
                "optout_url": "https://fixture.invalid/optout",
                "status_claim": "untested",
                "source": "synthetic fixture (SOM-DOC-11168 tests)",
                "submission_uuid": "fixture-sub-uuid-valid"}),
            submission("sub-chainbreak", "fixture-chainbreak", {
                "name": "Fixture Chainbreak",
                "source": "synthetic fixture",
                "prev": "0" * 64, "hash": "1" * 64,
                "submission_uuid": "fixture-sub-uuid-chainbreak"}),
            submission("sub-duplicate", "seed-broker-one", {
                "name": "Seed Broker One Again",
                "source": "synthetic fixture",
                "submission_uuid": "fixture-sub-uuid-duplicate"}),
            submission("sub-verified", "fixture-verified-claim", {
                "name": "Fixture Verified Claim",
                "status_claim": "verified",
                "source": "synthetic fixture",
                "submission_uuid": "fixture-sub-uuid-verified"}),
            submission("sub-nosource", "fixture-no-source", {
                "name": "Fixture No Source",
                "submission_uuid": "fixture-sub-uuid-nosource"}),
        ]

    def test_decide_run(self):
        self.write_state(self.fixture_submissions())
        proc = self.run_writer()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        chain = self.chain()
        # Exactly the two valid submissions landed (valid + the
        # downgraded verified claim); the chain still verifies.
        self.assertEqual(len(chain), 4)
        counts, failures = S.verify_chain_lines(
            self.records.read_text().splitlines())
        self.assertEqual(failures, [])
        self.assertEqual(counts, {"CHAIN": [4, 0], "HASH": [4, 0]})
        by_slug = {r["slug"]: r for r in chain}
        rec = by_slug["fixture-valid-broker"]
        self.assertTrue(rec["provisional"])
        self.assertEqual(rec["source_pin"], "fixture-sub-uuid-valid")
        self.assertEqual(rec["status"], "untested")
        self.assertEqual(by_slug["fixture-verified-claim"]["status"],
                         "untested")
        # Inbox: every fixture decided, reasons on the rejects.
        state = self.read_state()
        rows = {r["id"]: r for r in state["submissions"]}
        self.assertEqual(rows["sub-valid"]["status"], "accepted")
        self.assertEqual(rows["sub-valid"]["review"]["record_hash"],
                         rec["hash"])
        self.assertEqual(rows["sub-verified"]["status"], "accepted")
        self.assertIn("verified",
                      rows["sub-verified"]["review"]["notes"][0])
        self.assertEqual(rows["sub-chainbreak"]["status"], "rejected")
        self.assertIn("chain field",
                      rows["sub-chainbreak"]["review"]["reason"])
        self.assertEqual(rows["sub-duplicate"]["status"], "rejected")
        self.assertIn("already registered",
                      rows["sub-duplicate"]["review"]["reason"])
        self.assertEqual(rows["sub-nosource"]["status"], "rejected")
        self.assertIn("source citation",
                      rows["sub-nosource"]["review"]["reason"])
        # Mirror carries exactly the accepted records; manifest moved.
        self.assertEqual(len(state["registry_records"]), 4)
        manifest = json.loads(
            (self.registry / "MANIFEST.json").read_text())
        self.assertEqual(manifest["records"], 4)
        self.assertEqual(manifest["head_hash"], chain[-1]["hash"])
        # The log decided everything, once each.
        events = self.log_events()
        kinds = [e["event"] for e in events]
        self.assertEqual(kinds.count("accept"), 2)
        self.assertEqual(kinds.count("reject"), 3)
        self.assertEqual(kinds.count("run"), 1)

    def test_second_run_is_noop(self):
        self.write_state(self.fixture_submissions())
        self.assertEqual(self.run_writer().returncode, 0)
        chain_bytes = self.records.read_bytes()
        state_bytes = self.state_path.read_bytes()
        manifest_bytes = (self.registry / "MANIFEST.json").read_bytes()
        proc = self.run_writer()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("0 pending", proc.stdout)
        self.assertEqual(self.records.read_bytes(), chain_bytes)
        self.assertEqual(self.state_path.read_bytes(), state_bytes)
        self.assertEqual((self.registry / "MANIFEST.json").read_bytes(),
                         manifest_bytes)
        runs = [e for e in self.log_events() if e["event"] == "run"]
        self.assertEqual(len(runs), 2)
        self.assertEqual(runs[-1]["accepted"], 0)
        self.assertEqual(runs[-1]["rejected"], 0)

    def test_dry_run_writes_nothing(self):
        self.write_state(self.fixture_submissions())
        chain_bytes = self.records.read_bytes()
        state_bytes = self.state_path.read_bytes()
        proc = self.run_writer("--dry-run")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("would ACCEPT", proc.stdout)
        self.assertIn("would REJECT", proc.stdout)
        self.assertEqual(self.records.read_bytes(), chain_bytes)
        self.assertEqual(self.state_path.read_bytes(), state_bytes)
        self.assertFalse((self.registry / "writer-log.jsonl").exists())

    def test_reconcile_finishes_interrupted_accept(self):
        # A prior run minted + logged the accept, then died before
        # the mirror load and the status flip. The next run must
        # finish the steps without minting again.
        self.write_state([submission("sub-interrupted",
                                     "fixture-interrupted", {
            "name": "Fixture Interrupted",
            "source": "synthetic fixture",
            "submission_uuid": "fixture-sub-uuid-interrupted"})])
        rec = seed_record(self.records, "fixture-interrupted",
                          "Fixture Interrupted")
        with open(self.registry / "writer-log.jsonl", "w") as f:
            f.write(json.dumps({
                "event": "accept", "ts": "2026-12-08T00:00:00Z",
                "submission_id": "sub-interrupted",
                "slug": "fixture-interrupted",
                "record_hash": rec["hash"], "record_seq": 3}) + "\n")
        before = self.records.read_bytes()
        proc = self.run_writer()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("reconcile: 2 interrupted step(s)", proc.stdout)
        self.assertEqual(self.records.read_bytes(), before)
        # The MANIFEST follows the chain head even when the run
        # accepted nothing itself (the accept was an earlier run's).
        manifest = json.loads(
            (self.registry / "MANIFEST.json").read_text())
        self.assertEqual(manifest["records"], 3)
        self.assertEqual(manifest["head_hash"], rec["hash"])
        state = self.read_state()
        self.assertEqual(state["submissions"][0]["status"], "accepted")
        self.assertTrue(any(r["hash"] == rec["hash"]
                            for r in state["registry_records"]))

    def test_invalid_chain_refuses(self):
        self.write_state(self.fixture_submissions())
        with open(self.records, "a") as f:
            f.write('{"hash": "deadbeef", "prev": "wrong"}\n')
        proc = self.run_writer()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("chain INVALID", proc.stdout)


if __name__ == "__main__":
    unittest.main()
