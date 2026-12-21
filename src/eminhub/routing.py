"""Deterministic routing to installed local models."""
from dataclasses import dataclass
import json
from pathlib import Path
import re
from .retrieval import tokens
from .ollama import installed_model_name


@dataclass(frozen=True)
class Route:
    model: str
    category: str
    reason: str


class Router:
    CATEGORIES = ("code", "research", "general")
    # Match whole tokens after Turkish case folding. Keep code priority for mixed tasks.
    CODE = re.compile(
        r"code(?:s|r|base|bases)?|coding|debug(?:ger|ging|ged)?|python[23]?|javascript|rust|"
        r"kod(?:u|um|umu|umda|umun|un|unu|una|unda|da|dan|la\w*|u?muz\w*)?")
    RESEARCH = re.compile(
        r"research(?:ing)?|compare[ds]?|comparison|sources|araştir\w*|karşilaştir\w*|"
        r"kaynak(?:lar\w*|tan|ta|li)?|kaynağ(?:i|in|ini|inda|im|imiz)")

    @classmethod
    def classify(cls, message):
        words = tokens(message)
        if any(cls.CODE.fullmatch(word) for word in words) or any(
                left == "hata" and right.startswith("ayikla")
                for left, right in zip(words, words[1:])):
            return "code"
        if any(cls.RESEARCH.fullmatch(word) for word in words):
            return "research"
        return "general"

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
        category = self.classify(message)
        model = installed_model_name(self.models.get(category), installed)
        if model is not None:
            return Route(model, category, "Configured model is installed")
        fallback = installed_model_name(self.models["general"], installed)
        if fallback is not None:
            return Route(fallback, category, "Using general model")
        raise ValueError("No configured model is installed for this task")
