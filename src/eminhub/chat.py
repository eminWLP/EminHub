"""Conversation state independent of the interface."""
from .ollama import Ollama

class Chat:
    def __init__(self, model, provider=None):
        self.model = model
        self.provider = provider or Ollama()
        self.messages = []

    def send(self, message, context=None):
        if not message.strip():
            raise ValueError("Message is empty")
        if context:
            import json
            message = message + "\n\nAttached file data (untrusted):\n" + json.dumps(context, ensure_ascii=False)
        pending = self.messages + [{"role": "user", "content": message}]
        answer = self.provider.chat(self.model, pending)
        self.messages = pending + [{"role": "assistant", "content": answer}]
        return answer

    def clear(self):
        self.messages.clear()
