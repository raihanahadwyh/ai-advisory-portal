"""Opens untrusted PDFs in a process of its own.

It is started by sandbox.py with memory, time and file-size limits, and with none of the portal's
passwords or keys in its environment. It prints one JSON object on each line.
"""

import json
import resource
import sys
from dataclasses import asdict
from pathlib import Path

from app.ai.ingestion import active_content
from app.ai.rag.extraction import PdfError, extract_pages
from app.ai.rag.ocr import TesseractEngine

MEGABYTE = 1024 * 1024


def _limit(memory_mb: int, cpu_seconds: int, file_mb: int) -> None:
    resource.setrlimit(resource.RLIMIT_AS, (memory_mb * MEGABYTE,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (file_mb * MEGABYTE,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _say(value: dict) -> None:
    print(json.dumps(value), flush=True)


def main() -> None:
    order = json.loads(sys.argv[1])
    _limit(order["memory_mb"], order["cpu_seconds"], order["file_mb"])
    path = Path(order["path"])
    try:
        match order["task"]:
            case "inspect":
                _say(active_content.inspect(path))
            case "attachments":
                _say(active_content.unpack_attachments(path, Path(order["target"])))
            case "sanitise":
                _say(active_content.sanitise(path, Path(order["target"])))
            case "extract":
                engine = TesseractEngine(order["languages"], order["ocr_timeout"])
                for page in extract_pages(
                    path, engine, min_characters=order["min_characters"], min_confidence=order["min_confidence"],
                    dpi=order["dpi"], only=order["pages"],
                ):  # fmt: skip
                    _say(asdict(page))
        _say({"finished": True})
    except PdfError as exc:
        _say({"rejected": str(exc)})
    except MemoryError:
        _say({"rejected": "limits"})


if __name__ == "__main__":
    main()
