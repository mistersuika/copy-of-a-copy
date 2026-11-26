import threading
import unittest
from http.client import HTTPConnection

from copy_of_a_copy.copyist import Settings
from copy_of_a_copy.lineage import Lineage
from copy_of_a_copy.server import DEFAULT_HOST, DEFAULT_PORT, Gallery, build_server

SMALL = Settings(glances=200, prototypes=12, rounds=3)


def small_gallery(generations=3, run=True):
    g = Gallery(seed=1, generations=generations, width=40, height=48)
    g.lineage = Lineage(1, 40, 48, SMALL)
    if run:
        g.run()
    return g


class GalleryTest(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(DEFAULT_HOST, "127.0.0.1")
        self.assertEqual(DEFAULT_PORT, 8772)

    def test_runs_to_the_end_and_caches(self):
        g = small_gallery()
        self.assertEqual(g.done, 3)
        self.assertIsNotNone(g.measures())
        self.assertIs(g.generation(2)[0], g.generation(2)[0])
        self.assertIsNone(g.generation(4))

    def test_nothing_ready_before_running(self):
        g = small_gallery(run=False)
        self.assertIsNone(g.generation(1))
        self.assertIsNone(g.measures())
        self.assertIsNotNone(g.generation(0))


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gallery = small_gallery()

    def setUp(self):
        self.httpd = build_server("127.0.0.1", 0, self.gallery)
        self.port = self.httpd.server_address[1]
        self.host = f"127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def request(self, method, path, headers=None, body=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            conn.close()

    def test_pages(self):
        for path in ("/", "/g/0", "/g/3", "/measures", "/style.css"):
            status, body, headers = self.request("GET", path)
            self.assertEqual(status, 200, path)
            self.assertGreater(len(body), 0)
        status, body, _ = self.request("GET", "/g/2")
        self.assertIn(b"Generation 2", body)
        self.assertIn(b"data:image/png;base64,", body)
        self.assertNotIn(b"<script", body.lower())
        self.assertNotIn(b"<form", body.lower())

    def test_security_headers(self):
        _, _, headers = self.request("GET", "/")
        csp = headers["Content-Security-Policy"]
        self.assertIn("default-src 'none'", csp)
        self.assertIn("form-action 'none'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertNotIn("script-src", csp)
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertNotIn("Python", headers["Server"])
        self.assertNotIn("Set-Cookie", headers)

    def test_foreign_host_refused(self):
        for host in ("evil.example", "evil.example:%d" % 1, "127.0.0.1"):
            status, _, _ = self.request("GET", "/", {"Host": host})
            self.assertEqual(status, 400, host)
        status, _, _ = self.request("GET", "/", {"Host": f"localhost:{self.port}"})
        self.assertEqual(status, 200)

    def test_unknown_paths(self):
        for path in ("/g/4", "/g/01", "/g/-1", "/g/1000", "/?x=1", "/g/1?x", "/g/1/", "/style.css?v",
                     "/../etc/passwd", "/" + "a" * 40, "/measures/"):
            status, _, _ = self.request("GET", path)
            self.assertEqual(status, 404, path)

    def test_read_only(self):
        for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
            status, _, headers = self.request(method, "/", body=b"")
            self.assertEqual(status, 405, method)
            self.assertEqual(headers["Allow"], "GET, HEAD")

    def test_head(self):
        status, body, headers = self.request("HEAD", "/g/1")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"")
        self.assertGreater(int(headers["Content-Length"]), 0)


class WaitingTest(unittest.TestCase):
    def test_waiting_page_refreshes(self):
        gallery = small_gallery(run=False)
        httpd = build_server("127.0.0.1", 0, gallery)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            conn = HTTPConnection("127.0.0.1", port, timeout=30)
            conn.request("GET", "/g/2")
            response = conn.getresponse()
            body = response.read()
            conn.close()
            self.assertEqual(response.status, 200)
            self.assertIn(b'http-equiv="refresh"', body)
            self.assertIn(b"0 of 3", body)
            self.assertNotIn(b"previous", body)
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
