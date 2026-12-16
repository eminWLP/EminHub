"""Opt-in end-to-end checks against a running local Ollama server."""
from pathlib import Path
import tempfile

from .assistant import ResearchAssistant, Step
from .chat import Chat
from .ollama import installed_model_name
from .workspace import Workspace


def live_smoke(provider, model, embedding_model=None):
    checks = []

    def check(name, action):
        try:
            action()
            checks.append({"name": name, "ok": True})
        except (OSError, RuntimeError, ValueError, AssertionError) as exc:
            checks.append({"name": name, "ok": False, "error": str(exc) or "Check failed"})

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    check("model_list", lambda: require(installed_model_name(model, provider.models()) is not None,
                                        "Chat model not installed"))
    if not checks[-1]["ok"]:
        return {"ok": False, "checks": checks}

    def chat():
        conversation = Chat(model, provider)
        answer = conversation.send("Reply with a short greeting.")
        require(isinstance(answer, str) and answer.strip(), "Empty chat response")
        require(len(conversation.messages) == 2, "Chat history was not saved")

    def stream():
        parts = []
        answer = provider.chat_stream(model, [{"role": "user", "content": "Say hello briefly."}], parts.append)
        require(bool(answer.strip()) and answer == "".join(parts), "Invalid stream")

    def structured():
        import json
        schema = {"type": "object", "properties": {"ready": {"type": "boolean"}},
                  "required": ["ready"], "additionalProperties": False}
        result = provider.structured_chat(model, [{"role": "user", "content": "Return ready as true."}], schema)
        decoded = json.loads(result)
        require(isinstance(decoded, dict) and isinstance(decoded.get("ready"), bool), "Invalid structured output")

    def workspace():
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.txt"
            path.write_text("The sample color is blue.", encoding="utf-8")
            store = Workspace(folder)
            assistant = ResearchAssistant(provider, model, store)
            steps = assistant.plan("What is the sample color? Use read_file on sample.txt.")
            require(isinstance(steps, list), "Invalid research plan")
            answer, evidence = assistant.answer(
                "What is the sample color?", [Step("read_file", "sample.txt")], approved=True)
            require(bool(answer.strip()) and "blue" in evidence[0]["result"], "Research failed")
            proposal = store.propose("sample.txt", "The sample color is green.")
            store.apply(proposal, approved=True)
            require("green" in store.read("sample.txt"), "Workspace edit failed")

    for name, action in (("chat", chat), ("stream", stream), ("structured", structured),
                         ("research_and_workspace", workspace)):
        check(name, action)
    if embedding_model:
        check("embedding", lambda: require(bool(provider.embed(embedding_model, ["EminHub test"])[0]),
                                          "Empty embedding"))
    return {"ok": all(item["ok"] for item in checks), "checks": checks}
