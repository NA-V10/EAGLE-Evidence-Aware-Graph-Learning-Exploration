from __future__ import annotations

from pathlib import Path

import pytest

from eagle.knowledge_base import KnowledgeBase

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _offline_providers(monkeypatch, tmp_path):
    """Tests never use the developer's .env providers: no network, no cost, no real keys.
    Environment variables take precedence over .env in pydantic-settings."""
    monkeypatch.setenv("EAGLE_EMBEDDING_PROVIDER", "hashing")
    monkeypatch.setenv("EAGLE_EMBEDDING_DIM", "384")
    monkeypatch.setenv("EAGLE_LLM_PROVIDER", "none")
    monkeypatch.setenv("EAGLE_LLM_EXTRACTION", "false")
    monkeypatch.setenv("EAGLE_DATA_DIR", str(tmp_path / "data"))
CORPUS = FIXTURES / "corpus"


def make_pdf(pages: list[str]) -> bytes:
    """Build a minimal valid PDF with one text line per page (no external deps)."""
    objs: list[bytes] = []
    n = len(pages)
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(n))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode())
    font_id = 3 + 2 * n
    for i, text in enumerate(pages):
        content_id = 4 + 2 * i
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {content_id} 0 R "
                    f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode())
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode()
        objs.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


@pytest.fixture
def kb() -> KnowledgeBase:
    return KnowledgeBase()


@pytest.fixture
def corpus_kb() -> KnowledgeBase:
    k = KnowledgeBase()
    for name in ("architecture.md", "deployment.md", "metrics.csv"):
        p = CORPUS / name
        k.ingest_bytes(p.read_bytes(), name, finalize=False)
    k.ingest_path(CORPUS / "orion")
    return k
