#!/usr/bin/env python3
# Ghost Catalog: SOM-DOC-11017 | somacomarchy.removeyourdata | SoMaCoSF
"""Tests for bin/ryd-ask's window arithmetic (v0.5.4):
forma-chat's budget, carried to the one-shot verb. A stub
lane with the founder's box's behavior stands in: the model
card reports max_model_len = the window, and a POST is
refused 400 when prompt + completion exceeds it — the
prompt counted from the messages as received (content chars
over the same 4 chars/token), the refusal in the server's
own sentence.

And for its Infomarchy writer (v0.5.6): a completed ask
against a usage-reporting stub lane folds into the SAME
ledger + projection bin/ryd-chat owns, keyed by the card's
model id, record-first (tracker absent still writes) — one
surface, one file, shared with a real ryd-chat ask.

Run: python3 -m unittest discover -s tests -v   (from the plugin root)
"""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ryd-ask binds its state dirs from the environment at
# import time; point them at a throwaway home first.
_TMP = tempfile.mkdtemp(prefix="ryd-ask-")
os.environ["XDG_STATE_HOME"] = _TMP

_loader = importlib.machinery.SourceFileLoader(
    "ryd_ask", os.path.join(ROOT, "bin", "ryd-ask"))
_spec = importlib.util.spec_from_loader("ryd_ask", _loader)
askmod = importlib.util.module_from_spec(_spec)
_loader.exec_module(askmod)

# bin/ryd-chat, loaded the same way, for the cross-verb
# fixture: a chat ask and an ask ask must accumulate into
# the SAME Infomarchy projection (one surface, one file).
_chat_loader = importlib.machinery.SourceFileLoader(
    "ryd_chat_for_ask_tests", os.path.join(ROOT, "bin", "ryd-chat"))
_chat_spec = importlib.util.spec_from_loader(
    "ryd_chat_for_ask_tests", _chat_loader)
chatmod = importlib.util.module_from_spec(_chat_spec)
_chat_loader.exec_module(chatmod)

COUNTS = {"needs_you": 3, "waiting": 5, "overdue": 1, "gone": 12,
          "open_clocks": 2, "next_due": None}


class StubLane(BaseHTTPRequestHandler):
    window = 4096
    always_refuse = False
    posts = 0
    bodies = []
    last_refusal = None

    def log_message(self, *args):
        pass

    def _send_json(self, payload, status=200):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/v1/models":
            self._send_json({"data": [{
                "id": "fake-model-1",
                "max_model_len": self.window}]})
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        StubLane.posts += 1
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        StubLane.bodies.append(body)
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
            StubLane.last_refusal = message
            self._send_json({"error": {
                "message": message,
                "type": "invalid_request_error"}}, status=400)
            return
        self._send_json({
            "choices": [{"message": {"content": "the plan"},
                         "finish_reason": "stop"}],
            "usage": {"total_tokens": 5}})


class Lane2048(StubLane):
    window = 2048


class Lane320(StubLane):
    window = 320


class LaneRefusing(StubLane):
    always_refuse = True


class AskCase(unittest.TestCase):
    handler = Lane2048

    def setUp(self):
        StubLane.posts = 0
        StubLane.bodies = []
        StubLane.last_refusal = None
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          self.handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self._counts = mock.patch.object(
            askmod, "probe_counts", lambda: dict(COUNTS))
        self._counts.start()
        self.addCleanup(self._counts.stop)

    def run_ask(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = askmod.main(["--port", str(self.port), *args])
        return rc, out.getvalue()


class TestAskClamp(AskCase):
    """Window 2048 on the card: the verb's 2048 ceiling
    does not fit beside its own system prompt, so the send
    carries the clamped budget and succeeds."""

    def test_ceiling_clamps_to_the_window(self):
        rc, out = self.run_ask("what next?")
        self.assertEqual(rc, 0)
        self.assertIn("the plan", out)
        body = StubLane.bodies[-1]
        estimate = askmod.estimate_prompt_tokens(body["messages"])
        expected = min(askmod.ASK_MAX_TOKENS,
                       2048 - estimate - askmod.WINDOW_MARGIN_TOKENS)
        self.assertLess(expected, askmod.ASK_MAX_TOKENS)
        self.assertEqual(body["max_tokens"], expected)


class TestAskRefusal(AskCase):
    """Window 320: the prompt alone (the system prompt is
    ~320 tokens estimated) leaves less than the completion
    floor. The ask refuses BEFORE any send — zero POSTs —
    with the numbers named."""

    handler = Lane320

    def test_prompt_alone_refuses_pre_send(self):
        rc, out = self.run_ask("what next?")
        self.assertEqual(rc, 0)
        self.assertIn("320-token window", out)
        self.assertIn("nothing useful remains", out)
        self.assertEqual(StubLane.posts, 0)


class TestAskServerWords(AskCase):
    """A lane that 400s despite the clamp: the failure line
    carries the server's own sentence verbatim — never the
    bare "HTTP Error 400: Bad Request"."""

    handler = LaneRefusing

    def test_400_body_text_in_failure_line_verbatim(self):
        rc, out = self.run_ask("what next?")
        self.assertEqual(rc, 0)
        self.assertIn("ryd-ask: the model did not answer", out)
        self.assertIn("HTTP 400", out)
        self.assertIn(StubLane.last_refusal, out)
        self.assertNotIn("Bad Request", out)


class UsageLane(StubLane):
    """StubLane reporting OpenAI-shaped usage, on both the
    whole-response path (ryd-ask's POST) and the streaming
    path (ryd-chat's POST), under a swappable card id and
    usage payload (class attributes, TwoModelTessera's
    idiom in test_chat.py)."""

    window = 4096
    model_id = "fake-model-1"
    usage_payload = {"prompt_tokens": 700,
                     "completion_tokens": 300,
                     "total_tokens": 1000}

    def do_GET(self):
        if self.path == "/v1/models":
            self._send_json({"data": [{
                "id": type(self).model_id,
                "max_model_len": self.window}]})
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        StubLane.posts += 1
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        StubLane.bodies.append(body)
        usage = type(self).usage_payload
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            chunk = {"choices": [{
                "delta": {"content": "the plan"},
                "finish_reason": None}]}
            self.wfile.write(("data: " + json.dumps(chunk)
                              + "\n\n").encode("utf-8"))
            usage_chunk = {"choices": [{
                "delta": {}, "finish_reason": "stop"}]}
            if usage is not None:
                usage_chunk["usage"] = dict(usage)
            self.wfile.write(("data: " + json.dumps(usage_chunk)
                              + "\n\n").encode("utf-8"))
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
            return
        payload = {"choices": [{
            "message": {"content": "the plan"},
            "finish_reason": "stop"}]}
        if usage is not None:
            payload["usage"] = dict(usage)
        self._send_json(payload)


class NoUsageLane(UsageLane):
    """A lane that reports no usage block at all."""

    usage_payload = None


class InfomarchyAskSetup:
    """The Infomarchy writer (v0.5.6, completing the
    surface's record): a completed ryd-ask folds the lane's
    usage into ryd-chat's shared ledger + projection,
    record-first. Each case isolates its own state home;
    ryd-chat's writer reads XDG_STATE_HOME at call time, so
    the fold lands there. Carries no tests of its own."""

    handler = UsageLane

    def setUp(self):
        StubLane.posts = 0
        StubLane.bodies = []
        UsageLane.model_id = "fake-model-1"
        UsageLane.usage_payload = {"prompt_tokens": 700,
                                   "completion_tokens": 300,
                                   "total_tokens": 1000}
        self.home = Path(tempfile.mkdtemp(prefix="ryd-ask-info-"))
        self.env_patch = mock.patch.dict(
            os.environ, {"XDG_STATE_HOME": str(self.home)})
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          self.handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        self.addCleanup(self.server.shutdown)
        tess = self.home / "omarchy" / "tessera"
        tess.mkdir(parents=True)
        (tess / "port").write_text(str(self.port))
        self._counts = mock.patch.object(
            askmod, "probe_counts", lambda: dict(COUNTS))
        self._counts.start()
        self.addCleanup(self._counts.stop)
        self.usage_file = (self.home / "omarchy" / "agents"
                           / "usage" / "somacomarchy-ryd.json")
        self.ledger_file = (self.home / "omarchy"
                            / "remove-your-data"
                            / "usage-ledger.json")

    def run_ask(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = askmod.main(["--port", str(self.port), *args])
        return rc, out.getvalue()

    def projection(self):
        return json.loads(self.usage_file.read_text())

class TestAskInfomarchy(InfomarchyAskSetup, unittest.TestCase):

    def test_completed_ask_writes_projection_tracker_absent(self):
        # Record-first: nothing seated, no agents dir at
        # all — the projection is still written, with the
        # ask's totals under the card's model id, the ledger
        # folded beside it, and the receipt on stdout after
        # the answer.
        self.assertFalse((self.home / "omarchy" / "agents").exists())
        rc, out = self.run_ask("what next?")
        self.assertEqual(rc, 0)
        self.assertIn("the plan", out)
        self.assertIn(
            "infomarchy: recorded 700 in / 300 out for fake-model-1",
            out)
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
        ledger = json.loads(self.ledger_file.read_text())
        self.assertEqual(
            ledger["models"]["fake-model-1"]["inputTokens"], 700)
        self.assertEqual(
            ledger["models"]["fake-model-1"]["outputTokens"], 300)
        self.assertEqual(ledger["todayTotalTokens"], 1000)

    def test_two_models_two_keys_separated_totals(self):
        self.run_ask("what next?")
        UsageLane.model_id = "fake-model-2"
        UsageLane.usage_payload = {"prompt_tokens": 10,
                                   "completion_tokens": 5,
                                   "total_tokens": 15}
        rc, out = self.run_ask("what next?")
        self.assertEqual(rc, 0)
        self.assertIn(
            "infomarchy: recorded 10 in / 5 out for fake-model-2",
            out)
        proj = self.projection()
        self.assertEqual(proj["todayTokensByModel"],
                         {"fake-model-1": 1000, "fake-model-2": 15})
        self.assertEqual(
            proj["modelUsage"]["fake-model-1"]["inputTokens"], 700)
        self.assertEqual(
            proj["modelUsage"]["fake-model-2"]["inputTokens"], 10)
        self.assertEqual(
            proj["modelUsage"]["fake-model-2"]["outputTokens"], 5)
        self.assertEqual(proj["todayTotalTokens"], 1015)
        self.assertEqual(proj["totalPrompts"], 2)

    def test_chat_and_ask_accumulate_in_same_projection(self):
        # A real ryd-chat ask (its context adapter stubbed —
        # the adapter is ryd-chat's own seam, covered in
        # test_chat.py), then a ryd-ask ask, against the same
        # lane and state home: both folds land in the ONE
        # projection, neither lost.
        block = {"ok": True, "system": "sys", "context": "ctx",
                 "history": []}
        with mock.patch.object(chatmod, "fetch_context",
                               lambda mode, depth: dict(block)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = chatmod.main(["ryd-chat", "ask",
                                   "chat question"])
        self.assertEqual(rc, 0)
        events = [json.loads(line)
                  for line in out.getvalue().splitlines()
                  if line.strip()]
        done = events[-1]
        self.assertEqual(done["event"], "done")
        self.assertTrue(done["infomarchy"]["written"],
                        done["infomarchy"])
        rc, ask_out = self.run_ask("what next?")
        self.assertEqual(rc, 0)
        self.assertIn("infomarchy: recorded 700 in / 300 out",
                      ask_out)
        proj = self.projection()
        self.assertEqual(proj["totalPrompts"], 2)
        self.assertEqual(proj["todayTotalTokens"], 2000)
        self.assertEqual(proj["todayTokensByModel"],
                         {"fake-model-1": 2000})
        self.assertEqual(
            proj["modelUsage"]["fake-model-1"]["inputTokens"], 1400)
        self.assertEqual(
            proj["modelUsage"]["fake-model-1"]["outputTokens"], 600)
        # One surface, one file.
        self.assertEqual(
            sorted(p.name for p in self.usage_file.parent.iterdir()),
            ["somacomarchy-ryd.json"])


class TestAskNoUsageReceipts(InfomarchyAskSetup, unittest.TestCase):
    """A lane that reports no usage: the receipt says so,
    in the founder's words, and nothing is written."""

    handler = NoUsageLane

    def test_no_usage_receipts_and_writes_nothing(self):
        rc, out = self.run_ask("what next?")
        self.assertEqual(rc, 0)
        self.assertIn("the plan", out)
        self.assertIn(
            "infomarchy: not recorded — lane reported no usage",
            out)
        self.assertFalse(self.usage_file.exists())
        self.assertFalse(self.ledger_file.exists())


if __name__ == "__main__":
    unittest.main()
