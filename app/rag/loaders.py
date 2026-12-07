"""Corpus loading for Markdown, plain text, PDF and CSV reference documents.

The loader is intentionally dependency-light: PyMuPDF for PDFs and the standard
library for everything else. Each returned document carries enough metadata to
produce a citation (file, title, page, doc_type).
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from pypdf import PdfReader

try:  # PyMuPDF is faster but its native DLL can be blocked by corporate policy.
    import pymupdf  # type: ignore
except Exception:  # pragma: no cover - platform dependent
    pymupdf = None

SUPPORTED_SUFFIXES = {".md", ".markdown", ".txt", ".pdf", ".csv"}

MAX_FILE_BYTES = 40 * 1024 * 1024
CSV_ROWS_PER_DOCUMENT = 25

# Filename / folder keywords -> doc_type used for metadata filtering.
DOC_TYPE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "refunds": ("refund", "cancel", "tdr", "cancellation"),
    "passes": ("pass", "season", "mst", "commuter"),
    "tickets": ("fare", "ticket", "booking", "uts", "booking", "class"),
    "timings": ("timing", "timetable", "schedule", "time-table", "departure"),
    "network": ("route", "network", "corridor", "line", "station", "map"),
    "ac_locals": ("ac_local", "ac-local", "air-conditioned", "airconditioned"),
    "safety": ("safety", "rule", "penalty", "security"),
}


@dataclass(slots=True)
class LoadedDocument:
    source: str
    title: str
    text: str
    doc_type: str = "general"
    page: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def discover_files(root: Path) -> list[Path]:
    """Return supported files under *root*, deterministically sorted."""

    if not root.exists():
        return []
    files = [
        path
        for path in root.rglob("*")
        if path.is_file()
        and path.suffix.lower() in SUPPORTED_SUFFIXES
        and not any(part.startswith(".") for part in path.relative_to(root).parts)
    ]
    return sorted(files, key=lambda p: str(p.relative_to(root)).lower())


def count_supported_files(root: Path) -> int:
    return len(discover_files(root))


def infer_doc_type(path: Path, text: str = "", front_matter: dict[str, str] | None = None) -> str:
    if front_matter and front_matter.get("doc_type"):
        return front_matter["doc_type"].strip().lower().replace(" ", "_")

    haystack = f"{path.parent.name} {path.stem}".lower()
    for doc_type, keywords in DOC_TYPE_KEYWORDS.items():
        if any(keyword in haystack for keyword in keywords):
            return doc_type
    return "general"


def _split_front_matter(text: str) -> tuple[dict[str, str], str]:
    """Parse a tiny YAML-ish ``---`` header without adding a YAML dependency."""

    if not text.lstrip().startswith("---"):
        return {}, text

    stripped = text.lstrip()
    end = stripped.find("\n---", 3)
    if end == -1:
        return {}, text

    block = stripped[3:end]
    body = stripped[end + 4 :]
    meta: dict[str, str] = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip().lower()] = value.strip().strip("'\"")
    return meta, body.lstrip("\n")


def _clean_title(value: str | None, fallback: str) -> str:
    if not value:
        return fallback
    value = re.sub(r"^#+\s*", "", value).strip()
    return value[:200] or fallback


def _read_text_file(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def _load_text_like(path: Path, root: Path) -> list[LoadedDocument]:
    raw = _read_text_file(path)
    front_matter, body = _split_front_matter(raw)

    title = _clean_title(
        front_matter.get("title"),
        _guess_title_from_body(body) or _stem_title(path),
    )
    doc_type = infer_doc_type(path, body, front_matter)
    source = _relative_source(path, root)

    if not body.strip():
        return []

    return [
        LoadedDocument(
            source=source,
            title=title,
            text=body,
            doc_type=doc_type,
            metadata={"suffix": path.suffix.lower()},
        )
    ]


def _load_pdf(path: Path, root: Path) -> list[LoadedDocument]:
    if pymupdf is not None:
        try:
            return _load_pdf_pymupdf(path, root)
        except Exception:  # pragma: no cover - fall back to pypdf
            pass
    return _load_pdf_pypdf(path, root)


def _load_pdf_pymupdf(path: Path, root: Path) -> list[LoadedDocument]:
    documents: list[LoadedDocument] = []
    source = _relative_source(path, root)

    with pymupdf.open(path) as pdf:
        raw_title = (pdf.metadata or {}).get("title") or ""
        title = _clean_title(raw_title, _stem_title(path))
        page_count = pdf.page_count

        for index, page in enumerate(pdf):
            text = page.get_text("text") or ""
            if not text.strip():
                continue
            documents.append(
                LoadedDocument(
                    source=source,
                    title=title,
                    text=text,
                    doc_type=infer_doc_type(path, text),
                    page=index + 1,
                    metadata={"page_count": page_count},
                )
            )

    return documents


def _load_pdf_pypdf(path: Path, root: Path) -> list[LoadedDocument]:
    documents: list[LoadedDocument] = []
    source = _relative_source(path, root)

    reader = PdfReader(str(path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:  # pragma: no cover - encrypted corpus is unsupported
            raise ValueError(f"encrypted PDF could not be opened: {exc}") from exc

    info = reader.metadata
    raw_title = getattr(info, "title", "") or ""
    title = _clean_title(raw_title, _stem_title(path))
    page_count = len(reader.pages)

    for index, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        if not text.strip():
            continue
        documents.append(
            LoadedDocument(
                source=source,
                title=title,
                text=text,
                doc_type=infer_doc_type(path, text),
                page=index + 1,
                metadata={"page_count": page_count},
            )
        )

    return documents


def _load_csv(path: Path, root: Path) -> list[LoadedDocument]:
    source = _relative_source(path, root)
    title = _stem_title(path)
    doc_type = infer_doc_type(path)
    documents: list[LoadedDocument] = []

    with path.open(newline="", encoding="utf-8-sig", errors="replace") as handle:
        rows = list(csv.reader(handle))

    if not rows:
        return []

    header = rows[0]
    data_rows = rows[1:] if len(rows) > 1 else rows

    for start in range(0, len(data_rows), CSV_ROWS_PER_DOCUMENT):
        lines: list[str] = []
        for row in data_rows[start : start + CSV_ROWS_PER_DOCUMENT]:
            if not any(cell.strip() for cell in row):
                continue
            pairs = []
            for column, cell in enumerate(row):
                if not cell.strip():
                    continue
                name = header[column] if column < len(header) and header[column].strip() else f"column_{column + 1}"
                pairs.append(f"{name.strip()}: {cell.strip()}")
            if pairs:
                lines.append(" | ".join(pairs))
        if not lines:
            continue
        chunk_index = start // CSV_ROWS_PER_DOCUMENT + 1
        documents.append(
            LoadedDocument(
                source=source,
                title=title,
                text="\n".join(lines),
                doc_type=doc_type,
                metadata={"csv_group": chunk_index, "row_start": start + 2},
            )
        )

    return documents


def load_document(path: Path, root: Path) -> list[LoadedDocument]:
    suffix = path.suffix.lower()
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"{path.name} is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB")
    if suffix in {".md", ".markdown", ".txt"}:
        return _load_text_like(path, root)
    if suffix == ".pdf":
        return _load_pdf(path, root)
    if suffix == ".csv":
        return _load_csv(path, root)
    return []


def load_corpus(root: Path) -> tuple[list[LoadedDocument], list[str]]:
    """Load every supported file. Returns ``(documents, skipped_reasons)``."""

    documents: list[LoadedDocument] = []
    skipped: list[str] = []

    for path in discover_files(root):
        try:
            loaded = load_document(path, root)
        except Exception as exc:  # pragma: no cover - defensive per-file isolation
            skipped.append(f"{_relative_source(path, root)}: {exc}")
            continue

        if not loaded:
            skipped.append(f"{_relative_source(path, root)}: no extractable text")
            continue
        documents.extend(loaded)

    return documents, skipped


def _relative_source(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def _stem_title(path: Path) -> str:
    return re.sub(r"[_\-]+", " ", path.stem).strip().title()


def _guess_title_from_body(body: str) -> str | None:
    for line in body.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        if candidate.startswith("#"):
            return candidate.lstrip("#").strip()
        if len(candidate) <= 120 and not set(candidate) <= set("-= "):
            return candidate
        return None
    return None


def iter_text_preview(documents: Iterable[LoadedDocument], limit: int = 200) -> list[str]:
    return [f"{doc.source}: {doc.text[:limit]!r}" for doc in documents]
