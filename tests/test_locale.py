import unittest

from eminhub.locale import translator


class LocaleTests(unittest.TestCase):
    def test_labels_and_fallback(self):
        self.assertEqual(translator("tr")("Send"), "Gönder")
        self.assertEqual(translator("en")("Send"), "Send")
        self.assertEqual(translator("tr")("Unknown"), "Unknown")
        with self.assertRaises(ValueError):
            translator("invalid")
