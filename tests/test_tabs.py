#!/usr/bin/env python3
# Ghost Catalog: SOM-DOC-11040 | somacomarchy.removeyourdata | SoMaCoSF
"""Tests for the tab restructure (SOM-DOC-11040): the panel's
tab seats, the State tab's data verbs, and the Docs seat.

Run: python3 -m unittest discover -s tests -v   (from the plugin root)

What is covered, black-box where a verb exists:
- bin/ryd-chat-state: the activeTab key — default, round-trip,
  rejection of a non-tab value (stored value untouched), and the
  pre-existing keys unaffected.
- bin/ryd-probe: the footprint block (ST3) against a fake state
  dir — sizes match the fixture files byte for byte; an empty
  state dir yields nulls, not a crash.
- bin/ryd-docs: list carries the four shipped docs; read returns
  the shipped text; the skill read is the declared excerpt
  (panel sections present, non-panel sections absent, preface
  naming the excerpt); unknown ids and verbs exit 2.
- Panel.qml: the six tab seats are wired (tab bar, selectTab,
  per-tab visibility), the State/Docs seats carry their clause
  markers, and the file is delimiter-balanced under the raw
  count the fleet's records use (the pre-edit file measures
  204/204 braces under it, per SOM-DOC-11017).

All state lives under throwaway dirs. No network, no real state
dir, no real engine.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAT_STATE = ROOT / "bin" / "ryd-chat-state"
PROBE = ROOT / "bin" / "ryd-probe"
DOCS = ROOT / "bin" / "ryd-docs"
PANEL = ROOT / "Panel.qml"

TABS = ["roster", "cases", "chat", "updates", "state", "docs"]


def run(cmd, env_extra=None):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(cmd, capture_output=True, text=True,
                          env=env, timeout=30)


class ActiveTabStateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.env = {"RYD_CHAT_STATE_DIR": self.tmp}

    def get(self):
        r = run([str(CHAT_STATE), "get"], self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_default_tab_is_roster(self):
        self.assertEqual(self.get()["activeTab"], "roster")

    def test_round_trip_every_tab(self):
        for tab in TABS:
            r = run([str(CHAT_STATE), "set", "activeTab", tab],
                    self.env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(self.get()["activeTab"], tab)

    def test_unknown_tab_rejected_and_value_kept(self):
        run([str(CHAT_STATE), "set", "activeTab", "docs"], self.env)
        r = run([str(CHAT_STATE), "set", "activeTab", "bogus"],
                self.env)
        self.assertEqual(r.returncode, 2)
        self.assertIn("activeTab", r.stderr)
        self.assertEqual(self.get()["activeTab"], "docs")

    def test_existing_keys_unaffected(self):
        s = self.get()
        self.assertEqual(s["maxTokens"], 8192)
        self.assertEqual(s["historyDepth"], 8)
        self.assertEqual(s["chatMode"], "ask")
        run([str(CHAT_STATE), "set", "activeTab", "chat"], self.env)
        run([str(CHAT_STATE), "set", "maxTokens", "4096"], self.env)
        s = self.get()
        self.assertEqual(s["activeTab"], "chat")
        self.assertEqual(s["maxTokens"], 4096)


class ProbeFootprintTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.state = Path(self.tmp) / "omarchy" / "remove-your-data"
        self.env = {"XDG_STATE_HOME": self.tmp}

    def probe(self):
        r = run([str(PROBE)], self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_empty_state_footprint_is_nulls_not_silence(self):
        out = self.probe()
        fp = out["footprint"]
        self.assertTrue(fp["state_dir"].endswith(
            "omarchy/remove-your-data"))
        self.assertIsNone(fp["db_bytes"])
        self.assertIsNone(fp["thread_bytes"])
        self.assertIsNone(fp["workspace_bytes"])

    def test_footprint_sizes_match_fixtures(self):
        ws = self.state / "workspace"
        ws.mkdir(parents=True)
        (ws / "takedown.db").write_bytes(b"x" * 1234)
        ident = self.state / "identity"
        ident.mkdir(parents=True)
        (ident / "records.jsonl").write_bytes(b"y" * 100)
        (self.state / "chat-thread.jsonl").write_bytes(b"z" * 42)
        backups = self.state / "backups" / "snap1"
        backups.mkdir(parents=True)
        (backups / "Panel.qml").write_bytes(b"q" * 500)
        out = self.probe()
        fp = out["footprint"]
        self.assertEqual(fp["db_bytes"], 1234)
        self.assertEqual(fp["identity_bytes"], 100)
        self.assertEqual(fp["thread_bytes"], 42)
        self.assertEqual(fp["backups_bytes"], 500)
        self.assertEqual(fp["workspace_bytes"], 1234)
        self.assertGreaterEqual(fp["total_bytes"], 1234 + 100 + 42 + 500)
        # The pre-existing contract keys are untouched by the
        # additive block.
        for key in ("engine", "server", "queue", "identity",
                    "workspace"):
            self.assertIn(key, out)


class IntakeCoverageProbeTests(unittest.TestCase):
    """The probe's intake + coverage blocks (SOM-DOC-11146):
    booleans and counts only, read from a fixture workspace DB."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.state = Path(self.tmp) / "omarchy" / "remove-your-data"
        self.env = {"XDG_STATE_HOME": self.tmp}

    def probe(self):
        r = run([str(PROBE)], self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def registry_total(self):
        records = ROOT / "registry" / "records.jsonl"
        return sum(1 for ln in records.read_text().splitlines()
                   if ln.strip())

    def write_db(self, statements):
        import sqlite3
        ws = self.state / "workspace"
        ws.mkdir(parents=True)
        con = sqlite3.connect(ws / "takedown.db")
        con.executescript("""
            CREATE TABLE person (id INTEGER PRIMARY KEY,
              legal_name TEXT, residency_country TEXT,
              residency_region TEXT, relationship TEXT,
              intake_complete INTEGER);
            CREATE TABLE identifier (id INTEGER PRIMARY KEY,
              person_id INTEGER, kind TEXT, value TEXT,
              normalized TEXT, scan INTEGER);
            CREATE TABLE broker_case (id INTEGER PRIMARY KEY,
              person_id INTEGER, broker_id INTEGER, status TEXT);
            CREATE TABLE privacy_request (id INTEGER PRIMARY KEY,
              person_id INTEGER, kind TEXT);
        """)
        for sql, args in statements:
            con.execute(sql, args)
        con.commit()
        con.close()

    def test_empty_state_intake_is_absent_not_invented(self):
        out = self.probe()
        intake = out["intake"]
        self.assertFalse(intake["primary_present"])
        self.assertFalse(intake["intake_complete"])
        self.assertIsNone(intake["criteria"])
        coverage = out["coverage"]
        self.assertEqual(coverage["brokers_total"], self.registry_total())
        self.assertEqual(coverage["brokers_started"], 0)
        self.assertEqual(coverage["brokers_not_started"],
                         self.registry_total())

    def test_intake_criteria_and_coverage_counts(self):
        self.write_db([
            ("INSERT INTO person VALUES (1, 'Fixture Person', 'US', "
             "'CA', 'self', 1)", ()),
            ("INSERT INTO identifier (person_id, kind) VALUES (1, 'name')",
             ()),
            ("INSERT INTO identifier (person_id, kind) VALUES (1, 'email')",
             ()),
            ("INSERT INTO identifier (person_id, kind) VALUES (1, 'city')",
             ()),
            ("INSERT INTO identifier (person_id, kind) VALUES (1, 'city')",
             ()),
            ("INSERT INTO broker_case (person_id, broker_id, status) "
             "VALUES (1, 1, 'waiting')", ()),
            ("INSERT INTO broker_case (person_id, broker_id, status) "
             "VALUES (1, 2, 'gone')", ()),
            ("INSERT INTO privacy_request (person_id, kind) "
             "VALUES (1, 'request')", ()),
            ("INSERT INTO privacy_request (person_id, kind) "
             "VALUES (1, 'note')", ()),
        ])
        out = self.probe()
        intake = out["intake"]
        self.assertTrue(intake["primary_present"])
        self.assertTrue(intake["intake_complete"])
        self.assertEqual(intake["people"], 1)
        self.assertEqual(intake["identifiers_total"], 4)
        self.assertEqual(intake["identifiers_by_kind"],
                         {"name": 1, "email": 1, "city": 2})
        self.assertEqual(intake["criteria"], {
            "name": True, "residency": True, "locality": True,
            "email": True, "phone": False, "keep": False})
        self.assertEqual(intake["criteria_met"], 4)
        self.assertEqual(intake["blocking_met"], 4)
        coverage = out["coverage"]
        self.assertEqual(coverage["brokers_started"], 2)
        self.assertEqual(coverage["brokers_gone"], 1)
        self.assertEqual(coverage["brokers_not_started"],
                         self.registry_total() - 2)
        self.assertEqual(coverage["requests_recorded"], 1)


class DocsVerbTests(unittest.TestCase):
    def test_list_carries_the_four_shipped_docs(self):
        r = run([str(DOCS), "list"])
        self.assertEqual(r.returncode, 0, r.stderr)
        docs = json.loads(r.stdout)["docs"]
        self.assertEqual([d["id"] for d in docs],
                         ["readme", "imbuement", "patches", "skill"])
        for d in docs:
            self.assertTrue(d["title"])
            self.assertTrue(d["note"])

    def test_read_readme_is_the_shipped_text(self):
        r = run([str(DOCS), "read", "readme"])
        self.assertEqual(r.returncode, 0, r.stderr)
        shipped = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(r.stdout, shipped if shipped.endswith("\n")
                         else shipped + "\n")

    def test_read_imbuement_record(self):
        r = run([str(DOCS), "read", "imbuement"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("SOM-DOC-11017", r.stdout)

    def test_skill_read_is_the_declared_excerpt(self):
        r = run([str(DOCS), "read", "skill"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("Excerpt of SKILL.md"))
        for present in ("## The bins, and when to call each",
                        "## Privacy rules (no exceptions, "
                        "no judgement calls)",
                        "## Failure behaviour"):
            self.assertIn(present, r.stdout)
        for absent in ("## Triggers", "## The recheck rules",
                       "## Narrating the escalation ladder"):
            self.assertNotIn(absent, r.stdout)

    def test_unknown_doc_and_verb_exit_2(self):
        self.assertEqual(run([str(DOCS), "read", "bogus"]).returncode, 2)
        self.assertEqual(run([str(DOCS), "bogus"]).returncode, 2)
        self.assertEqual(run([str(DOCS)]).returncode, 2)


class PanelTabWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qml = PANEL.read_text(encoding="utf-8")

    def test_tab_bar_and_selection_wired(self):
        for label in ("Roster", "Cases", "Chat", "Updates",
                      "State", "Docs"):
            self.assertIn(f'text: "{label}"', self.qml)
        self.assertIn("function selectTab(name)", self.qml)
        self.assertIn('saveChatSetting("activeTab", name)', self.qml)
        self.assertIn("root.onTabShown(root.activeTab)", self.qml)

    def test_groups_seated_on_their_tabs(self):
        for tab in ("roster", "cases", "chat", "updates"):
            self.assertIn(f'root.activeTab === "{tab}"', self.qml)
        # The pre-existing groups kept their not-missing gate.
        # 6 at SOM-DOC-11040; the graphical Overview seat
        # (SOM-DOC-11146) seats on the roster tab under the
        # same gate: 7.
        self.assertEqual(
            self.qml.count('&& probe.state !== "missing"'), 7)

    def test_state_and_docs_clause_markers(self):
        for marker in ("ST1", "ST2", "ST3", "ST4", "ST5",
                       "DC1", "DC2", "DC3", "DC4"):
            self.assertIn(marker, self.qml)
        self.assertIn("bin/ryd-docs", self.qml)

    def test_delimiter_balance(self):
        # The fleet's raw-count measure: it reproduces the
        # pre-edit file's recorded balance (204/204 braces,
        # SOM-DOC-11017), so a regression here is a real break.
        for open_c, close_c in (("{", "}"), ("(", ")"), ("[", "]")):
            self.assertEqual(self.qml.count(open_c),
                             self.qml.count(close_c),
                             f"unbalanced {open_c}{close_c}")


if __name__ == "__main__":
    unittest.main()
