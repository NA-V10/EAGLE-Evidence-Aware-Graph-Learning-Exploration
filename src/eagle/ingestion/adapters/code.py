"""Source-code adapter.

Python: parsed with the stdlib ``ast`` (never executed) into MODULE / IMPORT / CLASS / FUNCTION
elements with exact line spans, docstrings, base classes and called names.
Other languages: FILE element with line-windowed CODE_BLOCKs (tree-sitter support is on the roadmap).
"""

from __future__ import annotations

import ast
from pathlib import PurePosixPath

from eagle.canonical.models import CanonicalDocument, Element, ElementKind, SourceLocation, SourceType
from eagle.ingestion.base import decode_text, new_document

LANGUAGES = {
    ".py": "python", ".js": "javascript", ".ts": "typescript", ".java": "java", ".go": "go",
    ".rs": "rust", ".c": "c", ".h": "c", ".cpp": "cpp", ".cs": "csharp", ".rb": "ruby",
}
WINDOW_LINES = 60


def module_name_for(path: str) -> str:
    p = PurePosixPath(path.replace("\\", "/"))
    parts = list(p.with_suffix("").parts)
    if parts and parts[0] in ("src", "lib"):
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) or p.stem


def _called_names(node: ast.AST) -> list[str]:
    names: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name):
                names.add(f.id)
            elif isinstance(f, ast.Attribute):
                names.add(f.attr)
    return sorted(names)


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ast.unparse(node)


class CodeAdapter:
    name = "eagle.code@1"
    source_type = SourceType.CODE
    extensions = tuple(LANGUAGES)

    def parse(self, data: bytes, uri: str, *, workspace_id: str = "default",
              repo_path: str | None = None, commit: str | None = None) -> CanonicalDocument:
        text, warnings = decode_text(data)
        doc, b = new_document(data, uri, self.source_type, self.name, workspace_id=workspace_id)
        doc.warnings.extend(warnings)
        path = repo_path or uri
        ext = PurePosixPath(path.replace("\\", "/")).suffix.lower()
        lang = LANGUAGES.get(ext, "unknown")
        doc.metadata.extra.update({"language": lang, "path": path})
        if commit:
            doc.metadata.extra["commit"] = commit
        base_loc = {"path": path, "commit": commit}
        if lang == "python":
            try:
                self._parse_python(text, doc, b, path, base_loc)
                return doc
            except SyntaxError as e:
                doc.warnings.append(f"python syntax error at line {e.lineno}; falling back to line windows")
        self._windows(text, doc, b, base_loc, lang)
        return doc

    def _windows(self, text, doc, b, base_loc, lang) -> None:
        lines = text.splitlines()
        f = b.make(ElementKind.FILE, title=base_loc["path"], location=SourceLocation(**base_loc))
        for start in range(0, len(lines), WINDOW_LINES):
            seg = "\n".join(lines[start:start + WINDOW_LINES])
            if seg.strip():
                f.children.append(b.make(ElementKind.CODE_BLOCK, seg, attributes={"language": lang},
                                         location=SourceLocation(**base_loc, line_start=start + 1,
                                                                 line_end=min(start + WINDOW_LINES, len(lines)))))
        doc.root.children.append(f)

    def _parse_python(self, text, doc, b, path, base_loc) -> None:
        tree = ast.parse(text)
        modname = module_name_for(path)
        lines = text.splitlines()
        mod = b.make(ElementKind.MODULE, ast.get_docstring(tree) or "", title=modname,
                     location=SourceLocation(**base_loc, symbol=modname, line_start=1, line_end=max(1, len(lines))),
                     attributes={"qualname": modname})
        doc.root.children.append(mod)
        doc.metadata.title = modname

        def seg(node) -> str:
            return "\n".join(lines[node.lineno - 1: node.end_lineno])

        def visit(body, parent: Element, prefix: str) -> None:
            for node in body:
                loc = dict(base_loc, line_start=getattr(node, "lineno", None), line_end=getattr(node, "end_lineno", None))
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    if isinstance(node, ast.Import):
                        targets = [a.name for a in node.names]
                    else:
                        base = ("." * node.level) + (node.module or "")
                        targets = [f"{base}.{a.name}" if base else a.name for a in node.names]
                        targets = [self._resolve_relative(t, modname, path) for t in targets]
                    parent.children.append(b.make(ElementKind.IMPORT, ast.unparse(node),
                                                  location=SourceLocation(**loc),
                                                  attributes={"targets": targets}))
                elif isinstance(node, ast.ClassDef):
                    qn = f"{prefix}.{node.name}"
                    el = b.make(ElementKind.CLASS, seg(node), title=node.name,
                                location=SourceLocation(**loc, symbol=qn),
                                attributes={"qualname": qn, "bases": [_dotted(x) for x in node.bases],
                                            "docstring": ast.get_docstring(node) or ""})
                    parent.children.append(el)
                    visit(node.body, el, qn)
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qn = f"{prefix}.{node.name}"
                    parent.children.append(b.make(
                        ElementKind.FUNCTION, seg(node), title=node.name,
                        location=SourceLocation(**loc, symbol=qn),
                        attributes={"qualname": qn, "signature": f"{node.name}({ast.unparse(node.args)})",
                                    "docstring": ast.get_docstring(node) or "", "calls": _called_names(node),
                                    "async": isinstance(node, ast.AsyncFunctionDef)}))

        visit(tree.body, mod, modname)

    @staticmethod
    def _resolve_relative(target: str, modname: str, path: str) -> str:
        if not target.startswith("."):
            return target
        level = len(target) - len(target.lstrip("."))
        pkg_parts = modname.split(".")
        if not path.replace("\\", "/").endswith("__init__.py"):
            pkg_parts = pkg_parts[:-1]
        base = pkg_parts[: len(pkg_parts) - (level - 1)] if level > 1 else pkg_parts
        rest = target.lstrip(".")
        return ".".join([*base, rest]) if rest else ".".join(base)
