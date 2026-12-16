import unittest

from eminhub.chat import prompt_window


def message(role, text):
    return {"role": role, "content": text}


class PromptWindowTests(unittest.TestCase):
    def test_keeps_complete_recent_turns(self):
        history = [message("user", "old"), message("assistant", "answer"),
                   message("user", "new"), message("assistant", "reply")]
        current = message("user", "now")
        self.assertEqual(prompt_window(history, current, 12), history[-2:] + [current])
        self.assertEqual(len(history), 4)

    def test_never_sends_orphan_assistant_or_incomplete_turn(self):
        history = [message("assistant", "orphan"), message("user", "unfinished")]
        current = message("user", "now")
        self.assertEqual(prompt_window(history, current), [current])
        with self.assertRaises(ValueError):
            prompt_window(history, current, 2)
