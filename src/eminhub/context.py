"""Bounded, opt-in note context for chat messages."""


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
    return context or None
