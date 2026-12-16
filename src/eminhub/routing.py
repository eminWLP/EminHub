"""Deterministic routing to installed local models."""
from dataclasses import dataclass
import json
from pathlib import Path
from .retrieval import fold_text


@dataclass(frozen=True)
class Route:
    model: str
    category: str
    reason: str


class Router:
    CATEGORIES = ("code", "research", "general")
    KEYWORDS = {
        "code": ("code", "debug", "python", "javascript", "kod", "hata ayıkla"),
        "research": ("research", "compare", "sources", "araştır", "karşılaştır", "kaynak"),
    }

    def __init__(self, models):
        if not isinstance(models, dict) or not isinstance(models.get("general"), str) or not models["general"].strip():
            raise ValueError("Routing configuration requires a general model")
        if any(key not in self.CATEGORIES or not isinstance(value, str) or not value.strip()
               for key, value in models.items()):
            raise ValueError("Invalid routing configuration")
        self.models = dict(models)

    @classmethod
    def load(cls, path):
        with Path(path).open(encoding="utf-8") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError("Routing configuration exceeds size limit")
        return cls(json.loads(raw))

    def select(self, message, installed):
        installed = set(installed)
        folded = fold_text(message)
        category = next((name for name, words in self.KEYWORDS.items()
                         if any(fold_text(word) in folded for word in words)), "general")
        model = self.models.get(category)
        if model in installed:
            return Route(model, category, "Configured model is installed")
        fallback = self.models["general"]
        if fallback in installed:
            return Route(fallback, category, "Using general model")
        raise ValueError("No configured model is installed for this task")
