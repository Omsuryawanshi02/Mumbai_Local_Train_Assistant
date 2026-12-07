"""Heading-aware text chunking sized for embedding models.

The splitter works on paragraph blocks, keeps headings as section metadata and
never mixes two sections in one chunk. Long single paragraphs (tables are the
usual culprit) are hard-split on sentence/line boundaries.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

from app.rag.loaders import LoadedDocument

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_TABLE_RULE = re.compile(r"^[\s\-=+|]+$")


@dataclass(slots=True)
class Chunk:
    id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


def split_document(document: LoadedDocument, chunk_size: int = 900, overlap: int = 150) -> list[Chunk]:
    if chunk_size < 200:
        raise ValueError("chunk_size must be at least 200 characters")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be non-negative and smaller than chunk_size")

    blocks = _paragraph_blocks(document.text)
    if not blocks:
        return []

    units = _assign_sections(blocks)
    if not units:
        return []

    raw_chunks: list[tuple[str | None, str]] = []
    buffer: list[str] = []
    buffer_len = 0
    current_section: str | None = None

    def flush() -> None:
        nonlocal buffer, buffer_len
        text = "\n\n".join(buffer).strip()
        if text:
            raw_chunks.append((current_section, text))
        buffer = []
        buffer_len = 0

    for section, block in units:
        if current_section is not None and section != current_section:
            flush()
            current_section = section
        elif current_section is None:
            current_section = section

        for piece in _split_long_block(block, chunk_size):
            piece_len = len(piece)
            if buffer and buffer_len + piece_len + 2 > chunk_size:
                tail = _tail_text("\n\n".join(buffer), overlap)
                flush()
                room = chunk_size - piece_len - 2
                if tail and room > 0:
                    buffer = [tail[-room:]]
                    buffer_len = len(buffer[0])
            buffer.append(piece)
            buffer_len += piece_len + 2
    flush()

    chunks: list[Chunk] = []
    for index, (section, text) in enumerate(raw_chunks):
        metadata: dict[str, Any] = {
            "source": document.source,
            "title": document.title,
            "doc_type": document.doc_type,
            "section": section or document.title,
            "chunk_index": index,
        }
        if document.page is not None:
            metadata["page"] = document.page
        for key, value in document.metadata.items():
            metadata.setdefault(key, value)

        digest = hashlib.sha1(
            f"{document.source}|{document.page}|{section}|{index}|{text}".encode("utf-8")
        ).hexdigest()[:32]
        chunks.append(Chunk(id=digest, text=text, metadata=metadata))

    return chunks


def split_documents(
    documents: list[LoadedDocument], chunk_size: int = 900, overlap: int = 150
) -> list[Chunk]:
    chunks: list[Chunk] = []
    for document in documents:
        chunks.extend(split_document(document, chunk_size=chunk_size, overlap=overlap))
    return chunks


def _paragraph_blocks(text: str) -> list[str]:
    normalised = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks: list[str] = []
    current: list[str] = []

    for line in normalised.split("\n"):
        if line.strip():
            current.append(line.rstrip())
        elif current:
            blocks.append("\n".join(current).strip())
            current = []
    if current:
        blocks.append("\n".join(current).strip())

    return [block for block in blocks if block]


def _assign_sections(blocks: list[str]) -> list[tuple[str | None, str]]:
    units: list[tuple[str | None, str]] = []
    current_section: str | None = None

    for block in blocks:
        is_single_line = "\n" not in block
        if is_single_line and _looks_like_heading(block):
            current_section = _clean_heading(block)
            continue
        units.append((current_section, block))

    return units


def _looks_like_heading(line: str) -> bool:
    value = line.strip()
    if not value or len(value) > 72:
        return False
    if value.startswith("#"):
        return True
    if _TABLE_RULE.match(value):
        return False
    if value.startswith(("-", "+", "|", "*", "•", ">")):
        return False
    if value.endswith((".", ",", ";", ":", "?", "!")):
        return False
    if "http://" in value or "https://" in value:
        return False

    words = value.split()
    if len(words) > 9:
        return False

    letters = [word for word in words if any(char.isalpha() for char in word)]
    if not letters:
        return False

    capitalised = sum(1 for word in letters if word[0].isupper())
    title_like = capitalised >= max(1, (len(letters) + 1) // 2)
    all_caps = value.isupper()

    return bool(title_like or all_caps)


def _clean_heading(line: str) -> str:
    return re.sub(r"^#+\s*", "", line.strip()).strip()


def _split_long_block(block: str, chunk_size: int) -> list[str]:
    if len(block) <= chunk_size:
        return [block]

    pieces = [piece for piece in re.split(r"(?<=\n)|(?<=[.!?])\s+", block) if piece]
    windows: list[str] = []
    window: list[str] = []
    window_len = 0

    for piece in pieces:
        piece_len = len(piece)
        if piece_len > chunk_size:
            if window:
                windows.append("".join(window).strip())
                window = []
                window_len = 0
            for start in range(0, piece_len, chunk_size):
                windows.append(piece[start : start + chunk_size].strip())
            continue

        if window and window_len + piece_len > chunk_size:
            windows.append("".join(window).strip())
            window = []
            window_len = 0
        window.append(piece)
        window_len += piece_len

    if window:
        windows.append("".join(window).strip())

    return [window for window in windows if window]


def _tail_text(text: str, overlap: int) -> str:
    if overlap <= 0:
        return ""

    tail = text[-overlap:]

    # Prefer starting the overlap at a sentence or line boundary so the next
    # chunk does not begin mid-sentence.
    boundary = re.search(r"(?<=[.!?;])\s+", tail)
    if boundary:
        tail = tail[boundary.end() :]
    else:
        # Fall back to a word boundary so overlap does not begin mid-word.
        first_space = tail.find(" ")
        if 0 <= first_space < len(tail) // 2:
            tail = tail[first_space + 1 :]

    return tail.strip()
