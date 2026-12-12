"""Ingestion-time input validation: size limits, type checks, path safety, SSRF guards."""

from __future__ import annotations

import ipaddress
import socket
from pathlib import Path
from urllib.parse import urlparse


class IngestionRejected(ValueError):
    """Raised when input fails validation. Never partially ingested."""


# Magic-byte signatures for binary formats we accept. Text formats are checked for NUL bytes.
_MAGIC = {
    ".pdf": [b"%PDF-"],
    ".xlsx": [b"PK\x03\x04"],
    ".docx": [b"PK\x03\x04"],
    ".pptx": [b"PK\x03\x04"],
}
_TEXT_EXTS = {".md", ".markdown", ".txt", ".csv", ".tsv", ".html", ".htm", ".json", ".py", ".js", ".ts",
              ".java", ".go", ".rs", ".rst", ".yaml", ".yml", ".toml", ".c", ".cpp", ".h", ".cs", ".rb"}


def validate_payload(data: bytes, uri: str, max_bytes: int) -> None:
    if len(data) > max_bytes:
        raise IngestionRejected(f"{uri}: {len(data)} bytes exceeds limit {max_bytes}")
    if not data:
        raise IngestionRejected(f"{uri}: empty payload")
    ext = Path(uri).suffix.lower()
    if ext in _MAGIC and not any(data.startswith(m) for m in _MAGIC[ext]):
        raise IngestionRejected(f"{uri}: content does not match declared type {ext}")
    if ext in _TEXT_EXTS and b"\x00" in data[:8192]:
        raise IngestionRejected(f"{uri}: binary content in text file")


def safe_join(root: Path, relative: str) -> Path:
    """Resolve ``relative`` under ``root``; reject traversal outside root (incl. via symlinks)."""
    root_r = root.resolve()
    target = (root_r / relative).resolve()
    if root_r != target and root_r not in target.parents:
        raise IngestionRejected(f"path escapes root: {relative}")
    return target


def check_url(url: str, allowed_schemes: list[str]) -> None:
    """SSRF guard: allowed scheme, and host must not resolve to private/loopback/link-local ranges.

    Note: callers must also disable redirects or re-check every redirect target, and pin the
    resolved IP for the actual connection to avoid DNS-rebinding.
    """
    parsed = urlparse(url)
    if parsed.scheme not in allowed_schemes:
        raise IngestionRejected(f"scheme '{parsed.scheme}' not allowed")
    if not parsed.hostname:
        raise IngestionRejected("URL has no host")
    try:
        infos = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror as e:
        raise IngestionRejected(f"cannot resolve host {parsed.hostname}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise IngestionRejected(f"host {parsed.hostname} resolves to non-public address {ip}")
