import json
import os
import sys
import threading
import time
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import server
import tracing

server.log.setLevel("WARNING")
TRACE, PARENT = "a" * 32, "b" * 16


class TestTraceparent(unittest.TestCase):
    def test_valid_header(self):
        self.assertEqual(tracing.parse_traceparent(f"00-{TRACE}-{PARENT}-01"), (TRACE, PARENT, True))
        self.assertEqual(tracing.parse_traceparent(f"00-{TRACE}-{PARENT}-00"), (TRACE, PARENT, False))

    def test_malformed_headers_are_ignored(self):
        bad = (None, "", "nonsense", f"00-{'0' * 32}-{PARENT}-01", f"00-{TRACE}-{'0' * 16}-01", f"00-{TRACE}-{PARENT}")
        for header in bad:
            with self.subTest(header=header):
                self.assertIsNone(tracing.parse_traceparent(header))


class TestExport(unittest.TestCase):
    """The real service exporting to a fake collector over HTTP."""

    @classmethod
    def setUpClass(cls):
        cls.spans = []

        class Collector(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                for resource in body["resourceSpans"]:
                    cls.spans += resource["scopeSpans"][0]["spans"]
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *_args):
                pass

        cls.collector = HTTPServer(("127.0.0.1", 0), Collector)
        threading.Thread(target=cls.collector.serve_forever, daemon=True).start()
        state = server.State()
        state.tracer = tracing.Tracer("test", f"http://127.0.0.1:{cls.collector.server_address[1]}", interval=0.05)
        cls.httpd, _ = server.build_server("127.0.0.1", 0, state)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for srv in (cls.httpd, cls.collector):
            srv.shutdown()
            srv.server_close()

    def call(self, path, trace, flags="01", data=None):
        headers = {"traceparent": f"00-{trace}-{PARENT}-{flags}"}
        with urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, headers=headers)) as resp:
            resp.read()

    def wait_for(self, trace, count):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            found = [s for s in self.spans if s["traceId"] == trace]
            if len(found) >= count:
                return found
            time.sleep(0.02)
        self.fail(f"fewer than {count} spans for {trace}")

    def test_request_continues_the_callers_trace_with_a_child_span(self):
        trace = "1" * 32
        body = json.dumps({"service": "billing", "version": "1", "environment": "dev"}).encode()
        self.call("/api/deployments", trace, data=body)
        by_name = {s["name"]: s for s in self.wait_for(trace, 2)}
        root = by_name["POST /api/deployments"]
        self.assertEqual((root["kind"], root["parentSpanId"]), (tracing.SERVER, PARENT))
        self.assertEqual(by_name["store deployment"]["parentSpanId"], root["spanId"])

    def test_unsampled_and_probe_requests_are_not_exported(self):
        self.call("/api/deployments", "2" * 32, flags="00")
        self.call("/healthz", "3" * 32)
        self.call("/api/deployments", "4" * 32)
        self.wait_for("4" * 32, 1)  # sent last, so the others would already be here
        self.assertFalse([s for s in self.spans if s["traceId"] in ("2" * 32, "3" * 32)])


class TestFailureIsolation(unittest.TestCase):
    def test_full_queue_drops_instead_of_blocking(self):
        tracer = tracing.Tracer("test", "http://127.0.0.1:9", max_queue=1, interval=60)
        for _ in range(3):
            tracer.start("x").end()
        self.assertEqual(tracer.dropped, 2)

    def test_unreachable_collector_is_counted_not_raised(self):
        tracer = tracing.Tracer("test", "http://127.0.0.1:9", interval=60)
        tracer._export([{}])
        self.assertEqual(tracer.dropped, 1)


if __name__ == "__main__":
    unittest.main()
