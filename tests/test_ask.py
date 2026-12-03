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


if __name__ == "__main__":
    unittest.main()
