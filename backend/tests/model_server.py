"""TEST ONLY: serves the scripted fake over the OpenAI-compatible HTTP shape, for smoke and browser tests."""
import json
import os
import time
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fakes import FakeProvider


DOWN = False


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        global DOWN
        if self.path in ("/control/down", "/control/up"):  # lets browser tests simulate an outage
            DOWN = self.path.endswith("down")
        if self.path.startswith("/control") or DOWN:
            self.send_response(200 if self.path.startswith("/control") else 401)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        time.sleep(float(os.environ.get("MODEL_DELAY", "0")))
        schema = body["response_format"]["json_schema"]["schema"]
        text, i, o = FakeProvider().chat(body["messages"], schema)
        payload = json.dumps({"choices": [{"message": {"content": text}}],
                              "usage": {"prompt_tokens": i, "completion_tokens": o}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *a):
        pass


ThreadingHTTPServer(("127.0.0.1", 11555), Handler).serve_forever()
