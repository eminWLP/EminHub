import unittest

from eminhub.local_url import local_http_base
from eminhub.ollama import Ollama
from eminhub.searx import Searx


class LocalUrlTests(unittest.TestCase):
    def test_localhost_is_pinned_without_dns(self):
        self.assertEqual(local_http_base("http://localhost:11434/"), "http://127.0.0.1:11434")
        self.assertEqual(local_http_base("http://[::1]:8080"), "http://[::1]:8080")
        self.assertEqual(Ollama("http://localhost").base, "http://127.0.0.1")
        self.assertEqual(Searx("http://localhost:8080").base, "http://127.0.0.1:8080")

    def test_invalid_addresses_are_rejected(self):
        for address in ("https://localhost", "http://example.com", "http://localhost@evil.test",
                        "http://localhost:0", "http://localhost:99999", "http://localhost/?x=1",
                        "http://localhost\n", "http://user@localhost"):
            with self.subTest(address=address), self.assertRaises(ValueError):
                local_http_base(address)
