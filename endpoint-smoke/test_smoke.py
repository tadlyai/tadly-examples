import io
import json
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer

import smoke

KEY = "sk-test-SECRET123"


def serve(behaviour):
    """behaviour(path, auth, n) -> (status, body dict). n counts calls."""
    state = {"n": 0}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _do(self):
            state["n"] += 1
            if self.command == "POST":
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
            status, body = behaviour(self.path, self.headers.get("Authorization"), state["n"])
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        do_GET = do_POST = _do

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}/v1"


def awake(path, auth, n):
    if auth != "Bearer " + KEY:
        return 401, {"error": "bad key"}
    if path.endswith("/models"):
        return 200, {"data": [{"id": "my-model"}]}
    return 200, {"choices": [{"message": {"content": "ok"}}]}


class Smoke(unittest.TestCase):
    def go(self, behaviour, **kw):
        srv, url = serve(behaviour)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        args = dict(model=None, wake_timeout=5, request_timeout=2, interval=0.05)
        args.update(kw)
        return smoke.run(url, KEY, args["model"], args["wake_timeout"], args["request_timeout"], args["interval"], log=lambda s: None)

    def test_awake_succeeds(self):
        code, msg = self.go(awake)
        self.assertEqual(code, smoke.OK, msg)

    def test_sleeping_endpoint_wakes_within_timeout(self):
        # First three calls look like a GPU starting (503), then it answers.
        def b(path, auth, n):
            return (503, {"error": "starting"}) if n <= 3 else awake(path, auth, n)
        code, msg = self.go(b)
        self.assertEqual(code, smoke.OK, msg)

    def test_still_asleep_times_out_with_advice(self):
        code, msg = self.go(lambda *a: (503, {"error": "starting"}), wake_timeout=0.4)
        self.assertEqual(code, smoke.TIMEOUT)
        self.assertIn("--wake-timeout", msg)

    def test_auth_failure_does_not_retry(self):
        calls = []
        def b(path, auth, n):
            calls.append(n)
            return 401, {"error": "nope"}
        code, msg = self.go(b)
        self.assertEqual(code, smoke.AUTH)
        self.assertEqual(len(calls), 1)
        self.assertIn("API key", msg)

    def test_key_is_redacted_in_output(self):
        srv, url = serve(lambda p, a, n: (500, {"echo": KEY}))
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        out, err = io.StringIO(), io.StringIO()
        env = {"ENDPOINT_API_KEY": KEY}
        with unittest.mock.patch.dict("os.environ", env), redirect_stdout(out), redirect_stderr(err):
            code = smoke.main(["--url", url, "--model", "m", "--wake-timeout", "2"])
        self.assertEqual(code, smoke.FAIL)
        self.assertNotIn(KEY, out.getvalue() + err.getvalue())
        self.assertIn("***", out.getvalue() + err.getvalue())

    def test_missing_key_message_has_no_secret(self):
        err = io.StringIO()
        with unittest.mock.patch.dict("os.environ", {}, clear=True), redirect_stderr(err):
            self.assertEqual(smoke.main(["--url", "http://x/v1"]), smoke.FAIL)
        self.assertIn("ENDPOINT_API_KEY", err.getvalue())


import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()
