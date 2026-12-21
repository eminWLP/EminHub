"""Explicit, read-only document extraction from a selected workspace."""
from io import BytesIO
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

MAX_TEXT = 100_000
MAX_XML = 2_000_000
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _docx(data):
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            entries = [entry for entry in archive.infolist() if entry.filename == "word/document.xml"]
            if len(entries) != 1 or entries[0].file_size > MAX_XML or entries[0].flag_bits & 1:
                raise ValueError("Invalid or oversized DOCX document")
            with archive.open(entries[0]) as stream:
                xml = stream.read(MAX_XML + 1)
            if len(xml) > MAX_XML or b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper() or b"\x00" in xml:
                raise ValueError("Unsupported DOCX XML")
        root = ET.fromstring(xml)
    except (zipfile.BadZipFile, ET.ParseError, KeyError, RuntimeError) as exc:
        raise ValueError("Invalid DOCX document") from exc
    sections = []
    for index, paragraph in enumerate(root.iter(WORD + "p"), 1):
        text = "".join(node.text or "" for node in paragraph.iter(WORD + "t"))
        if text.strip():
            sections.append({"paragraph": index, "text": text})
    return sections


def _pdf(data):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("PDF extraction requires the optional pypdf package") from exc
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 200:
            raise ValueError("Encrypted or oversized PDF is unsupported")
        sections = []
        size = 0
        for index, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ""
            size += len(text)
            if size > MAX_TEXT:
                raise ValueError("Extracted text exceeds limit")
            sections.append({"page": index, "text": text})
        return sections
    except Exception as exc:
        raise ValueError("PDF extraction failed") from exc


def read_document(workspace, relative, query=None):
    from .knowledge import shared_path
    from .retrieval import fold_text
    from .knowledge import _excerpt
    if query is not None:
        if not isinstance(query, str) or len(query) > 256 or not fold_text(query.strip()):
            raise ValueError("Expected 1 to 256 query characters")
        needle = fold_text(query.strip())
    shared_path(workspace, relative)
    suffix = Path(relative).suffix.lower()
    if suffix not in (".docx", ".pdf"):
        raise ValueError("Select a DOCX or PDF file")
    data = workspace.read_bytes(relative)
    if data is None:
        raise FileNotFoundError(relative)
    sections = _docx(data) if suffix == ".docx" else _pdf(data)
    if sum(len(section["text"]) for section in sections) > MAX_TEXT:
        raise ValueError("Extracted text exceeds limit")
    if query is not None:
        hits = []
        for section in sections:
            pos = fold_text(section["text"]).find(needle)
            if pos >= 0:
                hits.append({**section, "text": _excerpt(section["text"], pos)})
                if len(hits) > 20:
                    break
        return {"path": str(relative), "sections": hits[:20], "limited": len(hits) > 20}
    return {"path": str(relative), "sections": sections}
