"""Runs worker.py for one file and reads its answers."""

import json
import logging
import os
import signal
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

from app.ai.rag.extraction import ExtractedPage, PdfError
from app.core.config import get_settings
from app.database.models import ExtractionMethod

log = logging.getLogger("app.documents")
_BACKEND = Path(__file__).parents[3]
_PASSED_ON = ("PATH", "LANG", "LC_ALL", "TESSDATA_PREFIX", "SYSTEMROOT")  # nothing secret


class InspectionFailed(Exception):
    """The process crashed or stopped early, so nothing is known about the file."""


def inspect(path: Path) -> dict:
    return _one({"task": "inspect", "path": str(path)})


def unpack_attachments(path: Path, folder: Path) -> int:
    return _one({"task": "attachments", "path": str(path), "target": str(folder)})["files"]


def sanitise(path: Path, target: Path) -> dict:
    return _one({"task": "sanitise", "path": str(path), "target": str(target)})


def extract(path: Path, pages: list[int] | None = None) -> Iterator[ExtractedPage]:
    """Read all pages, or only the given ones at a higher resolution."""
    settings = get_settings()
    order = {
        "task": "extract", "path": str(path), "pages": pages, "dpi": 300 if pages else settings.ocr_dpi,
        "languages": settings.ocr_languages, "ocr_timeout": settings.ocr_timeout_seconds,
        "min_characters": settings.ocr_min_characters, "min_confidence": settings.ocr_min_confidence,
    }  # fmt: skip
    for answer in _run(order):
        yield ExtractedPage(**{**answer, "method": ExtractionMethod(answer["method"])})


def _one(order: dict) -> dict:
    return list(_run(order))[0]


def _run(order: dict) -> Iterator[dict]:
    settings = get_settings()
    order |= {
        "memory_mb": settings.parser_memory_mb,
        "cpu_seconds": settings.parser_timeout_seconds,
        "file_mb": settings.max_upload_mb * 2,
    }
    environment = {name: os.environ[name] for name in _PASSED_ON if name in os.environ}
    process = subprocess.Popen(
        [sys.executable, "-m", "app.ai.ingestion.worker", json.dumps(order)],
        cwd=_BACKEND, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, start_new_session=True,
    )  # fmt: skip
    expired = threading.Event()

    def stop() -> None:
        expired.set()
        _kill(process)

    timer = threading.Timer(settings.parser_timeout_seconds, stop)
    timer.start()
    finished = False
    try:
        for line in process.stdout:
            answer = json.loads(line)
            if "rejected" in answer:
                raise PdfError(answer["rejected"])
            if "finished" in answer:
                finished = True
            else:
                yield answer
    except json.JSONDecodeError as exc:
        raise InspectionFailed("unreadable reply") from exc
    finally:
        timer.cancel()
        _kill(process)
        code = process.wait()
    if expired.is_set() or code == -signal.SIGXCPU:
        raise PdfError("limits")
    if not finished:
        log.error("PDF process stopped early", extra={"exit_code": code, "task": order["task"]})
        raise InspectionFailed(f"exit code {code}")


def _kill(process: subprocess.Popen) -> None:
    """Stop the process and any OCR it started."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
