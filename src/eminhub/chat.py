"""Conversation state independent of the interface."""
from .ollama import Ollama
import json

MAX_MESSAGE = 8192
MAX_ATTACHMENT = 16000
MAX_PROMPT = 32000

def validate_context(context):
    if len(json.dumps(context, ensure_ascii=False)) > MAX_ATTACHMENT:
        raise ValueError("Attachment exceeds chat context limit")
    return context


def prompt_window(history, current, budget=MAX_PROMPT):
    """Keep a suffix of complete turns and the current user message."""
    if len(current["content"]) > budget:
        raise ValueError("Current message exceeds prompt budget")
    turns = []
    for message in history:
        if message["role"] == "user":
            turns.append([message])
        elif message["role"] == "assistant" and turns and len(turns[-1]) == 1:
            turns[-1].append(message)
    remaining = budget - len(current["content"])
    selected = []
    for turn in reversed(turns):
        if len(turn) != 2:
            break
        cost = sum(len(message["content"]) for message in turn)
        if cost > remaining:
            break
        selected.append(turn)
        remaining -= cost
    return [message for turn in reversed(selected) for message in turn] + [current]

class Chat:
    def __init__(self, model, provider=None):
        self.model = model
        self.provider = provider or Ollama()
        self.messages = []

    def send(self, message, context=None, on_chunk=None, cancel_event=None):
        if not isinstance(message, str) or not message.strip() or len(message) > MAX_MESSAGE:
            raise ValueError("Message must contain 1 to 8192 characters")
        current = {"role": "user", "content": message}
        model_message = current.copy()
        if context:
            attachment = json.dumps(validate_context(context), ensure_ascii=False)
            model_message["content"] += "\n\nAttached file data (untrusted):\n" + attachment
        pending = self.messages + [current]
        prompt = prompt_window(self.messages, model_message)
        if on_chunk and cancel_event is not None and hasattr(self.provider, "chat_stream_cancellable"):
            answer = self.provider.chat_stream_cancellable(self.model, prompt, on_chunk, cancel_event)
        elif on_chunk:
            answer = self.provider.chat_stream(self.model, prompt, on_chunk)
        else:
            answer = self.provider.chat(self.model, prompt)
        self.messages = pending + [{"role": "assistant", "content": answer}]
        return answer

    def clear(self):
        self.messages.clear()
