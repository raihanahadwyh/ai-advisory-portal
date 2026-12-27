"""Finds and removes parts of a PDF that can act: scripts, attachments, launch actions, submitted forms.

Nothing is ever run. Ordinary web links are counted and kept, but the portal never opens them.
"""

from collections import Counter
from dataclasses import asdict
from pathlib import Path

import pikepdf

from app.ai.ingestion.injection import find
from app.ai.rag.extraction import PdfError

VERSION = f"pikepdf {pikepdf.__version__}"

_ACTIONS = {
    "/JavaScript": "script", "/Launch": "launch_action", "/SubmitForm": "form_submission", "/ImportData": "form_import",
    "/GoToR": "external_file_link", "/GoToE": "external_file_link", "/Rendition": "media", "/Movie": "media",
    "/Sound": "media", "/RichMediaExecute": "media",
}  # fmt: skip
_KEYS = {
    "/JS": "script", "/JavaScript": "script", "/AA": "automatic_action", "/EmbeddedFiles": "attachment",
    "/EF": "attachment", "/AF": "attachment", "/XFA": "dynamic_form", "/RichMediaContent": "media",
}  # fmt: skip
_ANNOTATIONS = {
    "/FileAttachment": "attachment", "/RichMedia": "media", "/Movie": "media", "/Screen": "media", "/Sound": "media",
    "/3D": "media",
}  # fmt: skip
_TEXT_KEYS = ("/Contents", "/TU", "/V", "/Title", "/RC", "/Alt", "/ActualText")


def inspect(path: Path) -> dict:
    """Page count, active content by kind, web links, and suspicious text outside the pages."""
    with _open(path) as pdf:
        found, texts = Counter(), []
        for item in pdf.objects:
            _walk(item, found, texts, remove=False)
        if _opening_action(pdf) is not None:
            found["automatic_action"] += 1
        for key, value in pdf.docinfo.items():
            texts.append((f"metadata {str(key).lstrip('/')}", str(value)))
        if "/Metadata" in pdf.Root:
            texts.append(("metadata XMP", pdf.Root.Metadata.read_bytes().decode("utf-8", "ignore")))
        links = found.pop("web_link", 0)
        # Also read all of them together, so orders split over several labels are still seen.
        texts.append(("text outside the pages", " ".join(text for place, text in texts if place != "metadata XMP")))
        suspicious = {
            hit.kind: {"place": place, **asdict(hit)} for place, text in reversed(texts) for hit in find(text)
        }
        return {
            "pages": len(pdf.pages),
            "active": dict(found),
            "web_links": links,
            "suspicious": list(suspicious.values()),
        }


def unpack_attachments(path: Path, folder: Path) -> dict:
    """Write out each attached file, so that it can be scanned. ClamAV does not open compressed ones inside a PDF."""
    with _open(path) as pdf:
        streams = {}
        for item in pdf.objects:
            if isinstance(item, pikepdf.Stream) and str(item.stream_dict.get("/Type", "")) == "/EmbeddedFile":
                streams[item.objgen] = item
            elif isinstance(item, pikepdf.Dictionary) and isinstance(item.get("/EF"), pikepdf.Dictionary):
                streams |= {s.objgen: s for s in item.EF.values() if isinstance(s, pikepdf.Stream)}
        for number, stream in enumerate(streams.values()):
            try:
                content = stream.read_bytes()
            except pikepdf.PdfError:
                content = stream.read_raw_bytes()  # an unknown encoding: scan it as it is
            (folder / f"{number}.bin").write_bytes(content)
        return {"files": len(streams)}


def sanitise(path: Path, target: Path) -> dict:
    """Write a copy without active content. Pages keep their order and number, so citations stay correct."""
    with _open(path) as pdf:
        pages = len(pdf.pages)
        for page in pdf.pages:
            if "/Annots" in page.obj:
                notes = [n for n in page.obj.Annots if isinstance(n, pikepdf.Dictionary)]
                page.obj.Annots = pikepdf.Array(n for n in notes if str(n.get("/Subtype", "")) not in _ANNOTATIONS)
        if _opening_action(pdf) is not None:
            del pdf.Root["/OpenAction"]
        for item in pdf.objects:
            _walk(item, Counter(), [], remove=True)
        pdf.remove_unreferenced_resources()
        pdf.save(target)
    left = inspect(target)
    if left["pages"] != pages or left["active"]:
        raise RuntimeError("the sanitised copy is not equivalent or not clean")
    return {"pages": pages}


def _open(path: Path) -> pikepdf.Pdf:
    try:
        return pikepdf.open(path)
    except pikepdf.PasswordError as exc:
        raise PdfError("encrypted") from exc
    except pikepdf.PdfError as exc:
        raise PdfError("damaged") from exc


def _opening_action(pdf: pikepdf.Pdf) -> object | None:
    """An action that runs when the file opens. Going to a page is harmless."""
    action = pdf.Root.get("/OpenAction")
    if isinstance(action, pikepdf.Dictionary) and str(action.get("/S", "")) != "/GoTo":
        return action
    return None


def _walk(item, found: Counter, texts: list[tuple[str, str]], remove: bool) -> None:
    """Visit one object and the direct objects inside it. Indirect ones are visited by the caller."""
    if isinstance(item, pikepdf.Array):
        for child in item:
            _descend(child, found, texts, remove)
        return
    fields = item.stream_dict if isinstance(item, pikepdf.Stream) else item
    if not isinstance(fields, pikepdf.Dictionary):
        return
    action = _ACTIONS.get(str(fields.get("/S", ""))) if isinstance(fields.get("/S"), pikepdf.Name) else None
    if action:
        found[action] += 1
        if remove:
            for key in list(fields.keys()):
                del fields[key]
            return
    elif str(fields.get("/S", "")) == "/URI":
        found["web_link"] += 1
    if not remove and (kind := _ANNOTATIONS.get(str(fields.get("/Subtype", "")))) and "/Rect" in fields:
        found[kind] += 1
    for key in list(fields.keys()):
        value = fields.get(key)
        # An empty table of attachments or scripts is not active content.
        if key in _KEYS and not action and not _is_empty(value):
            found[_KEYS[key]] += 1
            if remove:
                del fields[key]
                continue
        if not remove and key in _TEXT_KEYS and isinstance(value, pikepdf.String):
            place = {"/Title": "bookmark", "/V": "form field", "/TU": "form field"}.get(key, "note")
            texts.append((place, str(value)))
        _descend(value, found, texts, remove)


def _descend(child, found: Counter, texts: list, remove: bool) -> None:
    if isinstance(child, (pikepdf.Array, pikepdf.Dictionary)) and not child.is_indirect:
        _walk(child, found, texts, remove)


def _is_empty(value) -> bool:
    if isinstance(value, pikepdf.Array):
        return len(value) == 0
    if isinstance(value, pikepdf.Dictionary) and not isinstance(value, pikepdf.Stream):
        names = value.get("/Names")
        return "/Names" in value and len(value.keys()) == 1 and isinstance(names, pikepdf.Array) and len(names) == 0
    return False
