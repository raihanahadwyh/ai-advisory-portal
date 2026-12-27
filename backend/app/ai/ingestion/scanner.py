"""Talks to ClamAV. Only a complete scan counts; every other reply means "not scanned"."""

import socket
import struct
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings

_BLOCK = 256 * 1024


class ScanIncomplete(Exception):
    """The scanner is missing, slow or gave up. The file must stay in quarantine."""


@dataclass(frozen=True)
class ScanResult:
    signature: str | None  # name of the malware found
    engine: str  # version of the engine and its signatures

    @property
    def infected(self) -> bool:
        return self.signature is not None


class Scanner(Protocol):
    def version(self) -> str: ...

    def scan(self, path: Path) -> ScanResult: ...


class ClamAv:
    def __init__(self, host: str, port: int, timeout_seconds: int):
        self.host, self.port, self.timeout = host, port, timeout_seconds

    def version(self) -> str:
        return self._ask(b"zVERSION\0", timeout=10)

    def scan(self, path: Path) -> ScanResult:
        engine = self.version()
        reply = self._ask(b"zINSTREAM\0", path, self.timeout)
        verdict = reply.removeprefix("stream: ")
        if verdict == "OK":
            return ScanResult(None, engine)
        if verdict.endswith(" FOUND"):
            signature = verdict.removesuffix(" FOUND")
            # ClamAV reports this when it skipped part of a file, so nothing was proved either way.
            if signature.startswith("Heuristics.Limits.Exceeded"):
                raise ScanIncomplete("the file is over the scanner's own limits")
            return ScanResult(signature, engine)
        raise ScanIncomplete("the scanner reported an error")

    def _ask(self, command: bytes, path: Path | None = None, timeout: float = 10) -> str:
        deadline = time.monotonic() + timeout
        try:
            with socket.create_connection((self.host, self.port), timeout=10) as connection:
                connection.settimeout(min(timeout, 60))
                connection.sendall(command)
                if path is not None:
                    with path.open("rb") as stream:
                        while block := stream.read(_BLOCK):
                            connection.sendall(struct.pack("!I", len(block)) + block)
                            if time.monotonic() > deadline:
                                raise ScanIncomplete("the scan took too long")
                    connection.sendall(struct.pack("!I", 0))
                connection.settimeout(max(1.0, deadline - time.monotonic()))
                reply = b""
                while not reply.endswith(b"\0"):
                    if not (part := connection.recv(4096)):
                        break
                    reply += part
        except OSError as exc:  # includes timeouts and a connection closed halfway
            raise ScanIncomplete("the scanner did not answer") from exc
        text = reply.rstrip(b"\0").decode("utf-8", "replace").strip()
        if not text:
            raise ScanIncomplete("the scanner gave no answer")
        return text


def get_scanner() -> Scanner:
    settings = get_settings()
    if settings.clamav_host is None:
        raise ScanIncomplete("no scanner is configured")
    return ClamAv(settings.clamav_host, settings.clamav_port, settings.clamav_timeout_seconds)
