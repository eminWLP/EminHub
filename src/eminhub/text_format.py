"""Preserve UTF-8 BOM and unchanged line endings in the desktop editor."""
from difflib import SequenceMatcher
import re


def editor_text(raw):
    return raw.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def restore_format(original, edited):
    bom = "\ufeff" if original.startswith("\ufeff") else ""
    raw = original.removeprefix(bom) if bom else original
    old = re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$", raw)
    endings = [("\r\n" if x.endswith("\r\n") else "\n" if x.endswith("\n")
                else "\r" if x.endswith("\r") else "") for x in old]
    bodies = [line[:-len(end)] if end else line for line, end in zip(old, endings)]
    new = edited.split("\n")
    if new and new[-1] == "":
        new.pop()
        final_newline = True
    else:
        final_newline = False
    default = max(("\r\n", "\n", "\r"), key=endings.count) if any(endings) else "\n"
    mapped = {}
    for tag, a, b, c, d in SequenceMatcher(None, bodies, new, autojunk=True).get_opcodes():
        if tag in ("equal", "replace"):
            for i, j in zip(range(a, b), range(c, d)):
                mapped[j] = endings[i]
    output = []
    for i, line in enumerate(new):
        ending = mapped.get(i, default) or default
        if i == len(new) - 1 and not final_newline:
            ending = ""
        output.append(line + ending)
    return bom + "".join(output)
