#!/usr/bin/env python3
# Ghost Catalog: SOM-DOC-10974 | somacomarchy.removeyourdata | SoMaCoSF
"""Tests for the first-class identity layer (docs/IMBUEMENT.md).

Run: python3 -m unittest discover -s tests -v   (from the plugin root)

Synthetic data only. The fixture person does not exist; the fixture
workspace is built in a temp dir and never touches a real state dir.
"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))
import ryd_identity as R  # noqa: E402
import substrate as S  # noqa: E402 (imported by the adapter; used here)


def make_registry(path: Path) -> str:
    """A one-broker public registry fixture; returns the broker uuid."""
    uuid = R.mint("broker", {"kind": "broker", "slug": "whitepages",
                             "name": "Whitepages", "status": "verified",
                             "optout_url": "", "source": "fixture"})
    S.append(str(path), {"kind": "broker", "slug": "whitepages",
                         "name": "Whitepages", "status": "verified",
                         "optout_url": "", "source": "fixture",
                         "uuid": uuid, "lane": "ryd-broker",
                         "provisional": True})
    return uuid


def make_workspace_db(path: Path):
    con = sqlite3.connect(str(path))
    con.executescript("""
    CREATE TABLE broker (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
    CREATE TABLE broker_case (id INTEGER PRIMARY KEY,
      person_id INTEGER NOT NULL, broker_id INTEGER NOT NULL,
      listing_id INTEGER, privacy_request_id INTEGER,
      status TEXT NOT NULL DEFAULT 'waiting');
    CREATE TABLE privacy_request (id INTEGER PRIMARY KEY,
      person_id INTEGER NOT NULL, broker_id INTEGER NOT NULL,
      kind TEXT NOT NULL DEFAULT 'request',
      rendered_text TEXT NOT NULL, rendered_sha256 TEXT NOT NULL);
    CREATE TABLE clock (id INTEGER PRIMARY KEY,
      person_id INTEGER NOT NULL, broker_id INTEGER,
      kind TEXT NOT NULL, started_at_utc TEXT NOT NULL,
      due_at_utc TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open');
    CREATE TABLE broker_reply (id INTEGER PRIMARY KEY,
      case_id INTEGER NOT NULL, reply_class TEXT NOT NULL,
      evidence_sha256 TEXT NOT NULL, received_at_utc TEXT NOT NULL);
    """)
    con.execute("INSERT INTO broker VALUES (1, 'Whitepages')")
    con.execute("INSERT INTO broker VALUES (2, 'Unregistered Data LLC')")
    con.execute("INSERT INTO broker_case VALUES (1, 1, 1, NULL, 1, 'waiting')")
    con.execute("INSERT INTO privacy_request VALUES "
                "(1, 1, 1, 'request', 'fixture text', ?)",
                ("ab" * 32,))
    con.execute("INSERT INTO clock VALUES "
                "(1, 1, 1, 'legal_response', '2026-12-01T00:00:00Z', "
                "'2027-01-15T00:00:00Z', 'open')")
    con.execute("INSERT INTO broker_reply VALUES "
                "(1, 1, 'removed', ?, '2026-12-01T00:00:00Z')",
                ("cd" * 32,))
    con.commit()
    con.close()


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-test-"))
        self.store = self.tmp / "identity" / "records.jsonl"
        self.registry = self.tmp / "registry-records.jsonl"
        self.broker_uuid = make_registry(self.registry)
        self.db = self.tmp / "takedown.db"
        make_workspace_db(self.db)

    def build(self):
        return R.build_index(self.db, self.store, self.registry)


class TestMintDecode(Fixture):
    def test_round_trip_per_class(self):
        for cls, lane in R.LANES.items():
            uuid = R.mint(cls, {"class": cls, "fixture": True})
            fields = R.decode(uuid)
            self.assertEqual(fields["type"], int(lane["type"], 16), cls)
            self.assertEqual(fields["ns"], S.namespace_for(lane), cls)
            self.assertEqual(fields["ryd_class"], cls)
            self.assertEqual(fields["zone"], lane["zone"])

    def test_zones(self):
        for cls in R.LOCAL_CLASSES:
            self.assertEqual(R.LANES[cls]["zone"], "local")
        for cls in R.PUBLIC_CLASSES:
            self.assertEqual(R.LANES[cls]["zone"], "public")


class TestIndex(Fixture):
    def test_first_build_keys_every_class(self):
        summary = self.build()
        self.assertEqual(summary["minted"],
                         {"case": 1, "request": 1, "clock": 1,
                          "evidence": 1})
        self.assertEqual(summary["brokers_linked"], 1)
        self.assertEqual(summary["brokers_unlinked"], 1)
        counts, failures, _ = R.verify_store(self.store)
        self.assertEqual(failures, [])
        self.assertEqual(counts["CHAIN"], [4, 0])
        self.assertEqual(counts["HASH"], [4, 0])

    def test_reindex_is_idempotent(self):
        self.build()
        before = R.keyed_map(self.store)
        summary = self.build()
        self.assertEqual(sum(summary["minted"].values()), 0)
        self.assertEqual(sum(summary["already"].values()), 4)
        self.assertEqual(R.keyed_map(self.store), before)
        self.assertEqual(len(R.read_records(self.store)), 4)

    def test_request_commitment_is_the_frozen_text_hash(self):
        self.build()
        rec = [r for r in R.read_records(self.store)
               if r["class"] == "request"][0]
        self.assertEqual(rec["rendered_sha256"], "ab" * 32)
        self.assertEqual(rec["broker_uuid"], self.broker_uuid)

    def test_outcome_closes_request(self):
        self.build()
        keyed = R.keyed_map(self.store)
        rec = R.append_outcome(keyed["request:1"],
                               {"outcome": "recheck",
                                "recheck_outcome": "missing"},
                               self.store)
        self.assertEqual(rec["kind"], "outcome")
        _, failures, _ = R.verify_store(self.store)
        self.assertEqual(failures, [])
        self.assertEqual(R.counts(self.store, self.registry)
                         ["local"]["outcome"], 1)

    def test_outcome_refuses_a_non_request(self):
        self.build()
        keyed = R.keyed_map(self.store)
        with self.assertRaises(ValueError):
            R.append_outcome(keyed["case:1"],
                             {"outcome": "reply", "reply_class": "removed"},
                             self.store)


class TestTamper(Fixture):
    def test_tampered_line_fails_verification(self):
        self.build()
        lines = self.store.read_text(encoding="utf-8").splitlines()
        rec = json.loads(lines[1])
        rec["broker_uuid"] = None  # silent edit: history rewritten
        lines[1] = json.dumps(rec, sort_keys=True, separators=(",", ":"))
        self.store.write_text("\n".join(lines) + "\n", encoding="utf-8")
        _, failures, _ = R.verify_store(self.store)
        self.assertTrue(failures)


class TestPrivacy(Fixture):
    def test_clean_broker_submission_passes(self):
        body = R.build_submission_payload(
            "broker", "acme-data",
            {"name": "Acme Data", "optout_url": "https://acme.example/out",
             "status_claim": "untested", "source": "plugin-submission"},
            {"url": "https://acme.example/"})
        self.assertEqual(body["kind"], "broker")

    def test_local_class_kind_refused(self):
        with self.assertRaises(R.PrivacyRefusal):
            R.build_submission_payload("case", "x", {"name": "y"}, None)

    def test_local_key_refused(self):
        # a payload carrying a local-zone key is not broker intel
        with self.assertRaises(R.PrivacyRefusal):
            R.build_submission_payload(
                "broker", "x",
                {"name": "y", "status_claim": "untested",
                 "source": "plugin-submission", "person_id": 1}, None)
        # a whitelisted shape carrying a local-zone key nested deeper
        with self.assertRaises(R.PrivacyRefusal):
            R._scan_local({"payload": {"case_uuid": "whatever"}})

    def test_local_identity_value_refused(self):
        case_uuid = R.mint("case", {"class": "case", "fixture": True})
        with self.assertRaises(R.PrivacyRefusal):
            R.build_submission_payload(
                "broker", "x",
                {"name": case_uuid, "status_claim": "untested",
                 "source": "plugin-submission"}, None)

    def test_submission_identity_is_public_class(self):
        uuid = R.mint_submission("broker", "acme-data",
                                 {"name": "Acme Data"})
        self.assertEqual(R.class_of(uuid), "submission")


if __name__ == "__main__":
    unittest.main()
