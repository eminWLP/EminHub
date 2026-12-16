import unittest
from unittest.mock import patch

from eminhub.ollama import Ollama


class EmbedTests(unittest.TestCase):
    def test_embed_request_and_validation(self):
        provider = Ollama()
        with patch.object(provider, "request", return_value={"embeddings": [[0.1, 0.2]]}) as request:
            self.assertEqual(provider.embed("local", ["query"]), [[0.1, 0.2]])
            request.assert_called_once_with("/api/embed", {"model": "local", "input": ["query"]})
        with patch.object(provider, "request", return_value={"embeddings": [[float("nan")]]}):
            with self.assertRaises(ValueError):
                provider.embed("local", ["query"])
        with self.assertRaises(ValueError):
            provider.embed("local", ["x" * 4001])
