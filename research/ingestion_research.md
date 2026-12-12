# Document Ingestion Research: Docling, Unstructured, MarkItDown, code parsers, lightweight fallbacks

Research date: 2026-12-11. Sources: GitHub source read via raw.githubusercontent.com and the GitHub API, and PyPI JSON metadata (versions, licenses, wheel filenames).

Labels:
- **VERIFIED**: read in source code or official metadata during this session.
- **UNVERIFIED**: from memory or inference.

Target environment: Windows, Python 3.14, CPU only.

## 1. Docling (docling-project/docling + docling-core)

### Packaging, license, Python support

All facts in this table are VERIFIED.

| Item | Value |
|---|---|
| Version on main / PyPI | `2.158.0` (PyPI `docling` 2.158.0) |
| License | **MIT** for `docling`, `docling-slim`, `docling-core`, `docling-parse` and `docling-ibm-models` (pyproject and PyPI) |
| Python | `requires-python >=3.10,<4.0`. The classifiers list **3.10–3.14**. The OS classifiers list Windows. |
| Package split | The repo now publishes `docling-slim`, a modular base of about 8 dependencies. `docling` = `docling-slim[standard]`. `docling-client` is the third package. |
| Windows cp314 wheels | `docling-parse` 7.29.1 has `cp314-win_amd64`. `torch` 2.15.0 has `cp314-win_amd64`. `onnxruntime` 1.32.0 has cp314 win wheels. `pypdfium2` 5.15.2 has `py3-none-win_amd64`. `scipy`, `lxml` and `tiktoken` have cp314 win wheels. `rtree` has `py3-none-win_amd64`. |

**Dependency weight** (`pyproject.toml` extras, VERIFIED):

| Extra | What it pulls in |
|---|---|
| Base `docling-slim` | pydantic, docling-core, pydantic-settings, filetype, requests, certifi, pluggy, tqdm, langcodes. The file comments this as "~50MB". |
| `format-pdf` | pypdfium2 + docling-parse |
| `format-docx` / `format-pptx` / `format-xlsx` | python-docx / python-pptx + pylatexenc / openpyxl |
| `format-html` / `format-markdown` | beautifulsoup4 / marko |
| `convert-core` | numpy, pillow, rtree, scipy |
| `models-local` | **torch, torchvision, docling-ibm-models, accelerate, huggingface_hub**. This is the heavy part: the layout model and TableFormer. |
| `standard` (= `pip install docling`) | format-pdf, models-local, feat-ocr-rapidocr, format-office, format-web, latex, email, iwork, feat-chunking, extract-core, service-client, cli. **So plain `docling` pulls in torch.** |

Models are downloaded from HuggingFace on first use. They can be prefetched with `docling-tools models download`, which fetches the layout, TableFormer, picture classifier, code/formula and RapidOCR models into `~/.cache/docling/models`, and pointed to with `--artifacts-path`. VERIFIED from `docs/usage/advanced_options.md`.

The install docs recommend the PyTorch CPU index (`https://download.pytorch.org/whl/cpu`) for CPU-only installs (VERIFIED). The Windows example is not given explicitly, and the CPU torch cp314 Windows wheel on that index is UNVERIFIED. PyPI torch 2.15.0 does ship `cp314-win_amd64` (VERIFIED).

**NativePdfPipeline** (`docling/pipeline/native_pdf_pipeline.py`, VERIFIED) is a model-free PDF pipeline. Its docstring says:
- every text cell becomes a `TextItem` with a provenance box
- bitmaps become `PictureItem`s
- "no layout, OCR or table model runs ... the document has no reading order, headings or tables"

It runs on `docling-slim[format-pdf]` without torch. The exact set of extras it needs is UNVERIFIED.

### Supported input formats (`docling/datamodel/base_models.py::InputFormat`, VERIFIED)

DOCX, DOC, RTF, PPTX, PPT, HTML, MHTML, IMAGE, PDF, ASCIIDOC, MD, **CSV**, XLSX, XLS, ODT, ODS, ODP, XML_USPTO, XML_JATS, XML_XBRL, XML_DOCLANG, DCLX, METS_GBS, MEDIAWIKI, JSON_DOCLING, AUDIO, VIDEO, VTT, LATEX, EMAIL, EPUB, BOXNOTE, IWORK_PAGES/KEYNOTE/NUMBERS, EBCDIC, AFP, CALENDAR.

Note: legacy DOC, PPT and RTF probably need LibreOffice for conversion (UNVERIFIED).

### DoclingDocument data model (`docling_core/types/doc/document.py`, `items/*`, `common/reference.py`, `base.py`, VERIFIED)

`DoclingDocument` has these fields:
- `schema_name`, `version`, `name`
- `origin: DocumentOrigin {mimetype, binary_hash (uint64), filename, uri}`
- `body: GroupItem` (root of the reading-order tree); `furniture` (deprecated; headers and footers now use `content_layer`)
- **flat arrays**: `groups`, `texts` (TitleItem | SectionHeaderItem | ListItem | CodeItem | FormulaItem | FieldHeadingItem | FieldValueItem | TextItem), `pictures`, `tables`, `key_value_items`, `form_items`, `field_regions`, `field_items`, `tracks`
- `pages: dict[int, PageItem{page_no, size, image}]`

The tree is expressed with JSON-pointer refs. `NodeItem` has:
- `self_ref` (e.g. `#/texts/12`)
- `parent: RefItem`
- `children: list[RefItem]`
- `content_layer` (BODY / FURNITURE / ...)
- `meta`

`DocItem(NodeItem)` adds:
- `label: DocItemLabel`
- **`prov: list[ProvenanceItem]`**: a list, so one item can span pages
- `source` (media-track provenance)
- `comments: list[FineRef]`

`TextItem` adds `orig` (raw text) and `text` (sanitised), plus formatting and hyperlink fields. `SectionHeaderItem` has a `level`.

**`ProvenanceItem`**:
- `page_no: int` (1-based)
- `bbox: BoundingBox{l, t, r, b, coord_origin ∈ {TOPLEFT, BOTTOMLEFT}}`
- `charspan: tuple[int, int]`

The charspan is the span within the item's text covered by this prov entry. For a single-page item it is usually `(0, len(text))` (UNVERIFIED in general; the HTML backend sets `(0, len(text))`).

Tables: `TableItem.data: TableData` with `table_cells: list[TableCell]`. Each cell has these fields:
- `bbox`
- `row_span`, `col_span`
- `start/end_row_offset_idx`, `start/end_col_offset_idx` (half-open)
- `text`
- `column_header`, `row_header`, `row_section`, `fillable`

`RichTableCell` can reference nested items.

`DocItemLabel` values include caption, footnote, formula, list_item, page_header, page_footer, picture, section_header, table, text, title, document_index, code, checkbox_*, form, key_value_region, paragraph, reference, field_*, track.

`GroupLabel` values: list, chapter, section, **sheet**, **slide**, form_area, key_value_area, comment_section, inline, picture_area.

**Provenance per backend** (VERIFIED by grep of `docling/backend/*.py`):

| Backend | Provenance |
|---|---|
| PDF (standard and native pipelines) | real page_no + bbox in PDF points |
| XLSX (`msexcel_backend.py::_cell_prov`) | **each sheet is a "page"**. The bbox is in **cell units** `(col, row, col+col_span, row+row_span)`, 0-based, TOPLEFT, with charspan `(0, 0)`. Usable as a sheet + cell-range locator. |
| HTML | a prov is only produced when a rendered-bbox map exists (`_rendered_bbox_by_id`, i.e. the playwright `format-html-render` extra). Otherwise `None`. |
| DOCX, Markdown, CSV | no `ProvenanceItem` usage found in the backend → **no page or position provenance**. Only tree position (self_ref) and text. |

### Chunkers (`docling_core/transforms/chunker/*`, VERIFIED)

`HierarchicalChunker` walks the document structure and emits one chunk per item, with:
- `merge_list_items` (default True)
- a code chunking strategy
- `always_emit_headings`
- tables serialised as triplets by default (`TripletTableSerializer`)

`HybridChunker` adds tokenizer-aware refinement on top of the hierarchical chunks:
- splits oversized chunks
- `merge_peers=True` merges undersized neighbours that share headings
- `repeat_table_header=True`
- `max_tokens` comes from the tokenizer
- the tokenizer is either HuggingFace (needs `transformers`, from extra `docling-core[chunking]`) or OpenAI tiktoken (`docling-core[chunking-openai]`)

Both chunking extras also pull in semchunk, tree-sitter and grammars for python, c, javascript and typescript.

Other chunkers exist: `line_chunker.py`, `page_chunker.py`, `chunk_expander.py`.

`DocChunk.meta: DocMeta` has these fields:
- **`doc_items: list[DocItem]`**: the source items, with their prov. This is how page and bbox flow to chunks.
- `headings: list[str]`: the heading breadcrumb
- `captions` (deprecated)
- `origin: DocumentOrigin`

## 2. Unstructured (Unstructured-IO/unstructured)

All facts in this table are VERIFIED.

| Item | Value |
|---|---|
| Version | 0.27.39 on PyPI |
| License | **Apache-2.0** |
| Python | `>=3.11,<3.15` |

**Element types** (`unstructured/documents/elements.py`, VERIFIED): CheckBox, Text, Formula, CompositeElement (chunk output), FigureCaption, NarrativeText, Form, ListItem, Title, Address, EmailAddress, Image, PageBreak, Table, TableChunk, Header, Footer, CodeSnippet, PageNumber, FormKeysValues, DocumentData.

**ElementMetadata** (VERIFIED) has these fields:
- `page_number`
- `page_name` (sheet name)
- `coordinates: CoordinatesMetadata{points, system}` (the system is a pixel or point coordinate system)
- `parent_id`
- `category_depth`
- `text_as_html` (tables)
- `filename`, `filetype`, `languages`, `last_modified`
- `links`, `emphasized_text_*`
- `detection_class_prob`
- `is_continuation`
- `orig_elements` (pre-chunk elements)
- `header_footer_type`
- `image_base64`

`element_id` is a hash of the text and position by default (`id_to_hash`). The structure is a **flat list plus `parent_id`**, not a tree.

**Dependency weight** (pyproject, VERIFIED):
- The base install already includes spacy, numba, numpy, lxml, langdetect, python-magic, rapidfuzz, unstructured-client and others.
- The `pdf` / `image` extra adds pdfminer.six, pikepdf, pypdf, pdf2image (needs **poppler**), unstructured-pytesseract (needs **tesseract**), google-cloud-vision, and `unstructured-inference` (layout models, torch).
- **The markers install `unstructured-inference` on Windows only for Python 3.12.** On Windows with Python ≥ 3.13 it is excluded, so hi_res PDF layout is unavailable on Windows with Python 3.14.
- `pypandoc-binary` (for EPUB and ODT) is also excluded on Windows with Python ≥ 3.13.
- python-magic on Windows needs a libmagic DLL (UNVERIFIED this session; a long-standing known issue).

Verdict: heavy, and poorly suited to Windows with Python 3.14.

## 3. MarkItDown (microsoft/markitdown)

All facts in this table are VERIFIED.

| Item | Value |
|---|---|
| Version | 0.1.10 |
| License | **MIT** |
| Python | 3.10–3.14 (`<3.15`); pure-Python wheel |

What it does: it converts PDF, PPTX, DOCX, XLSX/XLS, images, audio, HTML, CSV/JSON/XML, ZIP, YouTube and EPUB into **Markdown for LLM consumption**. The README says it is "not the best option for high-fidelity document conversions."

The result object is `DocumentConverterResult(markdown: str, title: Optional[str])`, and that is all (`_base_converter.py`). There are **no page numbers, bboxes, element ids or offsets** in the output. PDF goes through pdfminer.six + pdfplumber; structure is lost except what survives as Markdown headings, lists and tables. Provenance is limited to "this file".

Base dependencies are light: beautifulsoup4, requests, markdownify, magika, charset-normalizer, defusedxml. Format extras are `[pdf]`, `[docx]` (mammoth), `[xlsx]` (pandas + openpyxl), `[pptx]`, etc. Image captioning and transcription use web services.

Verdict: acceptable only as a last-resort text fallback. It is **not** suitable as a canonical provenance source.

## 4. Code parsing

**Python stdlib `ast`** (VERIFIED in the Python 3.14 docs): nodes carry `lineno`, `col_offset`, `end_lineno` and `end_col_offset`. There are no dependencies and it is PSF-licensed. It handles Python only and drops comments. Use `tokenize` if comments matter.

**py-tree-sitter** (`tree-sitter` on PyPI), VERIFIED:
- Version 0.27.0, **MIT**, `>=3.11`, has **`cp314-win_amd64`** wheels.
- Nodes expose `start_byte`/`end_byte` and `start_point`/`end_point` (row, col).
- Usage: `Language(tree_sitter_python.language())`.

Grammar options (VERIFIED):
- **Individual grammars**, e.g. `tree-sitter-python` 0.25.0: MIT, `cp310-abi3-win_amd64` wheels (abi3, so cp314 works).
- **`tree-sitter-language-pack`** 2.1.1: MIT, `cp311-abi3-win_amd64` wheels, "Pre-compiled tree-sitter grammars for 426 programming languages", repo `xberg-io/tree-sitter-language-pack`. Individual grammar licenses inside the pack vary (UNVERIFIED; most are MIT).

Note: docling-core's chunking extra pins `tree-sitter >=0.25,<0.27`. EAGLE's own pin needs to be compatible if it installs both.

## 5. Lightweight fallbacks

**pypdf** 7.3.1, VERIFIED:
- **BSD-3-Clause**, pure Python (`py3-none-any`), `>=3.10`.
- `PageObject.extract_text(extraction_mode="plain"|"layout", visitor_text=...)`.
- Page-level text. The `visitor_text` callback receives the text matrices, from which approximate positions can be derived.
- No layout or table detection.
- pypdfium2 (BSD-3/Apache-2.0, win wheels) is an alternative with char boxes (`PdfTextPage.get_charbox`; UNVERIFIED API detail).

**openpyxl** 3.1.5, VERIFIED unless noted:
- **MIT**, pure Python.
- `load_workbook(data_only=False)` returns formulas as strings. `data_only=True` returns the cached values Excel last saved. The parameter is VERIFIED in the docs; the semantics are from memory, UNVERIFIED.
- `ws.merged_cells.ranges` gives merged ranges.
- Cells have `coordinate`, `row`, `column`, `data_type`, comments and hyperlinks.
- To get both the formula and the value, load the workbook twice.

**markdown-it-py** 4.3.0, VERIFIED:
- **MIT**, pure Python.
- `Token.map: list[int] | None`, documented as "Source map info. Format: `[line_begin, line_end]`" (`markdown_it/token.py`).
- Block tokens carry line ranges, which is good for line-precise Markdown provenance. Inline tokens do not.

## 6. Recommendation: EAGLE canonical document model (parser-independent)

Design principle: the parser output is *one rendering* of a document. EAGLE stores its own model, and records which parser and version produced it.

```
SourceDocument        id, uri, mime, sha256 (bytes), size, acquired_at, metadata
DocumentVersion       id, source_document_id, sha256, parser{name, version, config_hash},
                      created_at, page_count?, status, warnings[]
Block                 id (stable: hash(version_id, path, ordinal)), version_id,
                      kind ∈ {title, heading, paragraph, list_item, table, table_cell,
                              figure, caption, code, formula, footnote, header_footer,
                              sheet, slide, kv_pair, other},
                      parent_id, order_index, heading_path[] (breadcrumb), level?,
                      text (normalized), text_raw?, lang?, attrs{} (e.g. code language)
Table / TableCell     table block + cells{row, col, row_span, col_span, is_header,
                      text, formula?, cached_value?}
Locator (1..n per Block — "anchor")
                      kind ∈ {pdf_bbox, page, char_range, line_range, sheet_cell_range,
                              slide, dom_path, code_span, time_range}
                      page_no?, bbox{x0,y0,x1,y1, origin, unit: pt|cell|px}?,
                      char_start/char_end (into Block.text)?,
                      line_start/line_end?, sheet?, a1_range?, slide_no?,
                      byte_start/byte_end?, xpath?
Chunk                 id, version_id, block_ids[], text, token_count, heading_path,
                      char_offsets into concatenated block texts → locators derivable
```

Rules:
- Every Evidence or Claim points at `(block_id, char_start, char_end)`. The block's Locators resolve the citation to a page/bbox, a sheet/A1 range, a line range or a code span.
- Chunks are derived and disposable. Evidence never cites a chunk alone; it cites blocks and spans, so re-chunking never breaks provenance.
- Keep `text_raw` vs `text` (as Docling's `orig`/`text` does) so that offsets refer to a declared string.
- Store the parser name, version and config per version so that re-parsing produces a new DocumentVersion instead of mutating the existing one.

**Mapping Docling to EAGLE**:
- Iterate `doc.iterate_items()` in reading order (the API name is UNVERIFIED this session; it is long-standing).
- Each `DocItem` becomes a Block:
  - `label` → `kind`
  - `self_ref` → kept as `attrs.docling_ref`
  - `parent` → `parent_id`
  - `SectionHeaderItem.level` and the heading stack → `heading_path`
- Each `ProvenanceItem` becomes a Locator:
  - `page_no` → page_no
  - `bbox` → normalise to one `coord_origin` (convert BOTTOMLEFT to TOPLEFT using `pages[page_no].size.height`), unit=pt
  - `charspan` → char_start/char_end
- For XLSX output, translate `page_no` to the sheet name (via the `GroupLabel.SHEET` group) and the cell-unit bbox to an A1 range, with unit=cell.
- `TableItem.data.table_cells` → TableCell rows. Cell `bbox` → cell Locators.
- Items with an empty `prov` (DOCX, MD, HTML without rendering) get only a tree-path Locator. Do not invent pages for them.
- If HybridChunker is used, map `DocChunk.meta.doc_items[*].self_ref` back to Block ids.

## 7. Per-format parser recommendation for the MVP (Windows, Python 3.14, CPU, no GPU)

| Format | MVP parser | Provenance obtained | Notes |
|---|---|---|---|
| Markdown | **markdown-it-py** | line ranges per block (`token.map`) + char offsets | MIT, pure Python. Better provenance than Docling's MD backend. |
| Plain text / CSV | stdlib (`csv`, `io`) | line ranges / row numbers | none |
| Python code | **stdlib `ast`** | line/col spans, exact | zero dependencies |
| Other code | **tree-sitter** + `tree-sitter-language-pack` (or individual grammars) | byte and point spans | MIT, cp314/abi3 Windows wheels VERIFIED |
| XLSX | **openpyxl** directly (two loads: formulas + cached values) | sheet + A1 cell/range, merged ranges, formulas | Docling's XLSX backend (also openpyxl) loses formulas (UNVERIFIED). Use openpyxl for cell-exact evidence. |
| DOCX | **Docling** (`docling-slim[format-docx]`, no torch) | tree/heading path only (no page) | python-docx based. Pages are not knowable from DOCX without rendering anyway. |
| PPTX | **Docling** (`docling-slim[format-pptx]`) | slide = page_no (UNVERIFIED detail) + shapes | none |
| HTML | **Docling** (`format-html`) | DOM/tree path; bbox only with the playwright render extra | Alternative: BeautifulSoup directly. |
| PDF, born-digital (default) | **pypdf** per page as the guaranteed fallback. **Docling standard pipeline (CPU)** as the quality path, opt-in. | page (pypdf); page + bbox + reading order + tables (Docling) | The Docling standard pipeline needs torch (CPU, cp314 win wheel exists) and a model download. Prefetch with `docling-tools models download`. Alternatively, `NativePdfPipeline` gives page + bbox with no models but no reading order or tables. |
| PDF, scanned | Docling + RapidOCR (onnxruntime, cp314 win wheels exist) | page + bbox | Defer past the MVP; it is slow on CPU. |
| Anything else | MarkItDown as a last resort | file-level only | Flag the evidence as `low_provenance`. |

Do not use Unstructured for this target: hi_res/`unstructured-inference` is excluded on Windows with Python ≥ 3.13, the base install is heavy, and it needs poppler/tesseract.

Packaging advice: depend on `docling-slim[format-docx,format-pptx,format-html,format-pdf]` rather than `docling`, so torch is not pulled in by default. Make `models-local` an optional EAGLE extra (`eagle[pdf-layout]`). Run the actual install on Windows with cp314 in CI; resolver success is UNVERIFIED end-to-end.

## UNVERIFIED items (summary)

- An end-to-end `pip install docling` on Windows + Python 3.14 (only individual wheels were checked).
- CPU torch cp314 wheel on the PyTorch CPU index.
- Docling `iterate_items` API name; PPTX provenance details; whether DOCX/MD provenance is truly always empty (based on grep only); whether Docling's XLSX backend keeps formulas.
- The exact model weights licenses of the Docling layout and TableFormer models.
- openpyxl `data_only` semantics (from memory); pypdfium2 char-box API.
- python-magic requiring a libmagic DLL on Windows.
- Licenses of the individual grammars in tree-sitter-language-pack.

## References

1. Docling repository: https://github.com/docling-project/docling
   - `pyproject.toml` (docling-slim)
   - `packages/docling/pyproject.toml`
   - `docling/datamodel/base_models.py`
   - `docling/pipeline/native_pdf_pipeline.py`
   - `docling/backend/{msexcel,html,msword,md,csv}_backend.py`
   - `docs/getting_started/installation.md`
   - `docs/usage/advanced_options.md`
2. docling-core repository: https://github.com/docling-project/docling-core
   - `pyproject.toml`
   - `docling_core/types/doc/document.py`
   - `types/doc/items/node.py`
   - `types/doc/items/text.py`
   - `types/doc/items/table/table_data.py`
   - `types/doc/common/reference.py`
   - `types/doc/common/origin.py`
   - `types/doc/base.py`
   - `types/doc/labels.py`
   - `transforms/chunker/{hierarchical_chunker,hybrid_chunker,doc_chunk}.py`
3. Unstructured repository: https://github.com/Unstructured-IO/unstructured
   - `unstructured/documents/elements.py`
   - `pyproject.toml`
   - `LICENSE.md`
4. MarkItDown repository: https://github.com/microsoft/markitdown
   - `README.md`
   - `packages/markitdown/pyproject.toml`
   - `src/markitdown/_base_converter.py`
   - `converters/_pdf_converter.py`
   - `LICENSE`
5. py-tree-sitter: https://github.com/tree-sitter/py-tree-sitter (README, LICENSE)
6. tree-sitter-language-pack: https://pypi.org/project/tree-sitter-language-pack/
7. Python `ast` docs: https://docs.python.org/3.14/library/ast.html
8. markdown-it-py `token.py`: https://github.com/executablebooks/markdown-it-py/blob/master/markdown_it/token.py
9. pypdf `_page.py`: https://github.com/py-pdf/pypdf
10. openpyxl docs: https://openpyxl.readthedocs.io/en/stable/
11. PyPI JSON metadata (versions, licenses, wheel files): docling, docling-parse, docling-ibm-models, torch, onnxruntime, pypdfium2, rapidocr, tree-sitter, tree-sitter-python, tree-sitter-language-pack, pypdf, openpyxl, markdown-it-py, markitdown, unstructured, unstructured-inference, spacy, numba, lxml, scipy, rtree, tiktoken, semchunk. All at https://pypi.org/pypi/<name>/json
