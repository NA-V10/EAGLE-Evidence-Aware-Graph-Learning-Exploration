from __future__ import annotations

import io

import pytest

from conftest import CORPUS, make_pdf
from eagle.canonical.models import ElementKind
from eagle.ingestion.adapters.code import CodeAdapter
from eagle.ingestion.adapters.documents import HtmlAdapter, PypdfAdapter
from eagle.ingestion.adapters.markdown import MarkdownAdapter
from eagle.ingestion.adapters.tabular import CsvAdapter, XlsxAdapter, col_letter
from eagle.ingestion.chunking import StructuralChunker
from eagle.ingestion.security import IngestionRejected, safe_join, validate_payload


def test_markdown_structure_and_lines():
    data = (CORPUS / "architecture.md").read_bytes()
    doc = MarkdownAdapter().parse(data, "architecture.md")
    assert doc.metadata.title == "Orion Architecture"
    sections = {e.title: e for e in doc.find(ElementKind.SECTION)}
    assert {"Orion Architecture", "Components", "Performance"} <= set(sections)
    para = next(e for e in doc.find(ElementKind.PARAGRAPH) if "latency" in e.text)
    lines = data.decode().splitlines()
    assert "latency of Query Engine" in lines[para.location.line_start - 1]
    table = doc.find(ElementKind.TABLE)[0]
    assert table.attributes["columns"] == ["Component", "Language"]
    assert table.children[1].attributes["values"] == {"Component": "Query Engine", "Language": "Python"}


def test_markdown_is_deterministic():
    data = (CORPUS / "architecture.md").read_bytes()
    a = MarkdownAdapter().parse(data, "architecture.md")
    b = MarkdownAdapter().parse(data, "architecture.md")
    assert a.id == b.id
    assert [e.id for e, _ in a.elements()] == [e.id for e, _ in b.elements()]


def test_csv_rows_and_cells():
    doc = CsvAdapter().parse((CORPUS / "metrics.csv").read_bytes(), "metrics.csv")
    rows = doc.find(ElementKind.ROW)
    assert rows[1].attributes["values"]["latency"] == "95 ms"
    assert rows[1].location.row_index == 2
    cell = rows[1].children[1]
    assert cell.location.cell_range == "B2"


def test_xlsx_sheets_cells_and_formulas():
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Bench"
    ws.append(["system", "p95_ms", "p99_ms"])
    ws.append(["Orion", 120, "=B2*2"])
    buf = io.BytesIO()
    wb.save(buf)
    doc = XlsxAdapter().parse(buf.getvalue(), "bench.xlsx")
    sheet = doc.find(ElementKind.SHEET)[0]
    assert sheet.title == "Bench"
    row = doc.find(ElementKind.ROW)[1]
    assert row.location.sheet == "Bench" and row.location.row_index == 2
    c = row.children[2]
    assert c.location.cell_range == "C2" and c.attributes["formula"] == "=B2*2"
    # openpyxl-written files carry no cached formula values -> must be reported, not silently dropped
    assert any("formula without cached value" in w for w in doc.warnings)


def test_col_letter():
    assert [col_letter(i) for i in (0, 25, 26, 27, 701, 702)] == ["A", "Z", "AA", "AB", "ZZ", "AAA"]


def test_pdf_pages():
    doc = PypdfAdapter().parse(make_pdf(["Alpha page one text", "Beta page two text"]), "x.pdf")
    paras = doc.find(ElementKind.PARAGRAPH)
    assert [p.location.page for p in paras] == [1, 2]
    assert "Beta" in paras[1].text


def test_html_skips_scripts_and_keeps_structure():
    html = b"<html><head><title>T</title><script>alert('x')</script></head><body><h1>Top</h1><p>Hello <a href='https://e.x'>link</a></p><table><tr><th>k</th></tr><tr><td>v</td></tr></table></body></html>"
    doc = HtmlAdapter().parse(html, "p.html")
    assert doc.metadata.title == "T"
    texts = [e.text for e, _ in doc.elements()]
    assert not any("alert" in t for t in texts)
    p = doc.find(ElementKind.PARAGRAPH)[0]
    assert p.attributes["links"][0]["href"] == "https://e.x"
    assert doc.find(ElementKind.CELL)[1].text == "v"


def test_python_ast_symbols():
    src = (CORPUS / "orion/src/orion/engine.py").read_bytes()
    doc = CodeAdapter().parse(src, "orion/src/orion/engine.py", repo_path="src/orion/engine.py", commit="abc123")
    mod = doc.find(ElementKind.MODULE)[0]
    assert mod.title == "orion.engine"
    imports = [t for e in doc.find(ElementKind.IMPORT) for t in e.attributes["targets"]]
    assert "orion.store.VectorStore" in imports and "orion.store.cosine" in imports  # relative import resolved
    run = next(f for f in doc.find(ElementKind.FUNCTION) if f.title == "run")
    assert run.attributes["qualname"] == "orion.engine.QueryEngine.run"
    assert "search" in run.attributes["calls"]
    assert run.location.line_start is not None and run.location.commit == "abc123"


def test_chunker_respects_structure():
    doc = MarkdownAdapter().parse((CORPUS / "architecture.md").read_bytes(), "architecture.md")
    chunks = StructuralChunker().chunk(doc)
    kinds = {c.kind for c in chunks}
    assert "table_row" in kinds
    perf = [c for c in chunks if "latency" in c.text]
    assert perf and perf[0].section_path[-1] == "Performance"
    assert all("Ingest Service depends" not in c.text for c in perf)  # no cross-section chunks


def test_security_validation(tmp_path):
    with pytest.raises(IngestionRejected):
        validate_payload(b"not a pdf", "x.pdf", 1000)
    with pytest.raises(IngestionRejected):
        validate_payload(b"x" * 2000, "x.txt", 1000)
    with pytest.raises(IngestionRejected):
        validate_payload(b"a\x00b", "x.md", 1000)
    with pytest.raises(IngestionRejected):
        safe_join(tmp_path, "../etc/passwd")
    assert safe_join(tmp_path, "a/b.txt").name == "b.txt"


def test_idempotent_and_versioned_ingestion(kb):
    data = (CORPUS / "architecture.md").read_bytes()
    r1 = kb.ingest_bytes(data, "architecture.md")
    stats1 = kb.stats()
    r2 = kb.ingest_bytes(data, "architecture.md")
    assert r1.status == "created" and r2.status == "unchanged"
    assert kb.stats() == stats1
    r3 = kb.ingest_bytes(data.replace(b"120 ms", b"110 ms"), "architecture.md")
    assert r3.status == "new_version" and r3.version == 2
    assert all(c.source_version == 2 for c in kb.chunks.values())
    # old claim archived with validity end, new claim current
    assert any(c.value == "120 ms" and c.valid_until is not None for c in kb.claim_history.values())
    assert any(c.value == "110 ms" for c in kb.claims.values())


def test_rejected_and_unsupported(kb):
    assert kb.ingest_bytes(b"garbage", "x.pdf").status == "rejected"
    assert kb.ingest_bytes(b"data", "x.unknownext").status == "unsupported"


# ------------------------------------------------------------------ tables carry their column names
def _rows(adapter, text, uri):
    doc = adapter.parse(text.encode(), uri)
    return [c for c in StructuralChunker().chunk(doc) if c.kind == "table_row"]


def test_markdown_rows_are_searched_and_read_with_column_names_but_cited_exactly():
    rows = _rows(MarkdownAdapter(), "# Runs\n\n| System | R@2 | R@5 |\n|---|---|---|\n| E5 | 0.505 | 0.635 |\n", "r.md")
    assert len(rows) == 1
    c = rows[0]
    assert c.text == "E5 | 0.505 | 0.635" and c.location.line_start == 5
    assert c.labelled_text() == "System: E5; R@2: 0.505; R@5: 0.635"
    assert "R@5: 0.635" in c.context_text() and "R@5: 0.635" in c.reading_text()


def test_empty_repeated_and_missing_cells_keep_their_own_column():
    rows = _rows(MarkdownAdapter(), "| | F1 | F1 |\n|---|---|---|\n| a | 1 | 2 |\n| b | | 3 |\n| | | |\n", "r.md")
    assert [r.labelled_text() for r in rows] == ["a; F1: 1; F1: 2", "b; F1: 3"]


def test_html_table_rows():
    html = ("<h1>T</h1><table><tr><th>City</th><th>Pop</th><th>Area</th></tr>"
            "<tr><td><p>Bern</p></td><td></td><td>51</td></tr></table>")
    rows = _rows(HtmlAdapter(), html, "t.html")
    assert [r.labelled_text() for r in rows] == ["City: Bern; Area: 51"]  # 51 is not the population


@pytest.mark.parametrize("html", [
    "<table><tr><th>Name</th><td>Ann</td></tr><tr><th>Born</th><td>1970</td></tr></table>",  # headers on the side
    "<table><tr><th colspan='2'>Sizes</th><th>x</th></tr><tr><td>1</td><td>2</td><td>3</td></tr></table>",  # merged
    "<table><tr><td>a</td><td>b</td></tr><tr><td>1</td><td>2</td></tr></table>"])  # no headers
def test_html_tables_without_clear_headers_get_no_column_names(html):
    rows = _rows(HtmlAdapter(), html, "t.html")
    assert rows and all(r.labelled_text() == r.text for r in rows)


def test_context_for_a_model_names_the_columns():
    from eagle.knowledge_base import KnowledgeBase
    from eagle.retrieval.aer import AdaptiveEvidenceRetriever

    kb = KnowledgeBase()
    kb.ingest_bytes(b"# Runs\n\n| System | Recall |\n|---|---|\n| Falcon | 0.635 |\n", "r.md")
    r = AdaptiveEvidenceRetriever(kb).retrieve("What is the recall of Falcon?")
    c = next(c for c in r.chunks if "0.635" in c.text)
    assert c.text == "Falcon | 0.635" and c.labelled_text == "System: Falcon; Recall: 0.635"
    assert "Recall: 0.635" in r.to_text()
