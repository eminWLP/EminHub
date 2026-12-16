"""Bounded, opt-in note context for chat messages."""


def with_relevant_notes(store, message, attachment=None):
    if store is None or not isinstance(message, str):
        return attachment
    context = dict(attachment) if attachment else {}
    if "notes" in context:
        return context
    matches = store.retrieve(message, 3)
    if matches:
        context["notes"] = [
            {"id": note["id"], "content": note["content"][:2000]}
            for note in matches
        ]
    return context or None
