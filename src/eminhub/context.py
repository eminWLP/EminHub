"""Bounded, opt-in note context for chat messages."""
from .chat import validate_context


def file_context(workspace, paths):
    if (not isinstance(paths, list) or not 1 <= len(paths) <= 8
            or any(not isinstance(path, str) or not path.strip() for path in paths)):
        raise ValueError("Select 1 to 8 relative file paths")
    if len(set(paths)) != len(paths):
        raise ValueError("Duplicate file paths")
    files = []
    for path in paths:
        files.append({"path": path, "content": workspace.read(path)})
        validate_context({"files": files})
    return {"files": files}


def compact_notes(notes):
    """Keep selected note context within the attachment budget."""
    return [{"id": note["id"], "content": note["content"][:2000]}
            for note in notes[:3]]


def with_relevant_notes(store, message, attachment=None):
    if store is None or not isinstance(message, str):
        return attachment
    context = dict(attachment) if attachment else {}
    if "notes" in context:
        return context
    matches = store.retrieve(message, 3)
    if matches:
        context["notes"] = compact_notes(matches)
        while context["notes"]:
            try:
                return validate_context(context)
            except ValueError:
                context["notes"].pop()
        del context["notes"]
    return context or None
