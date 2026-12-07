from __future__ import annotations

from pathlib import Path

from app.rag.loaders import (
    count_supported_files,
    discover_files,
    infer_doc_type,
    load_corpus,
    load_document,
)


def _write_minimal_pdf(path: Path, pages: list[str]) -> None:
    """Write a tiny text PDF without any native dependency."""

    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{' '.join(f'{3 + 2 * i} 0 R' for i in range(len(pages)))}] /Count {len(pages)} >>".encode(),
    ]
    font_id = 3 + 2 * len(pages)

    for index, text in enumerate(pages):
        page_id = 3 + 2 * index
        content_id = page_id + 1
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Contents {content_id} 0 R "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>"
            ).encode()
        )
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
        objects.append(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
        )

    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"

    xref_position = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_position}\n%%EOF\n"
    ).encode()
    path.write_bytes(out)


def test_loads_markdown_with_front_matter(tmp_path: Path):
    path = tmp_path / "refunds.md"
    path.write_text(
        "---\ntitle: Refund Rules\ndoc_type: refunds\n---\n\n"
        "# Refunds\n\nSeason ticket refunds follow specific railway rules.\n",
        encoding="utf-8",
    )

    documents = load_document(path, tmp_path)

    assert len(documents) == 1
    document = documents[0]
    assert document.title == "Refund Rules"
    assert document.doc_type == "refunds"
    assert document.source == "refunds.md"
    assert "Season ticket refunds" in document.text
    assert "---" not in document.text


def test_loads_plain_text(tmp_path: Path):
    path = tmp_path / "network.txt"
    path.write_text("Mumbai Suburban Railway Network\n\nCR and WR operate the network.\n", encoding="utf-8")

    documents = load_document(path, tmp_path)

    assert documents[0].title == "Mumbai Suburban Railway Network"
    assert documents[0].doc_type == "network"


def test_loads_pdf_page_by_page(tmp_path: Path):
    path = tmp_path / "timetable.pdf"
    _write_minimal_pdf(
        path,
        [
            "Western Railway Up timetable: Virar 22:55",
            "Central Railway timetable: CSMT 05:10",
        ],
    )

    documents = load_document(path, tmp_path)

    assert [document.page for document in documents] == [1, 2]
    assert "Virar 22:55" in documents[0].text
    assert documents[1].doc_type == "timings"


def test_loads_csv_in_row_groups(tmp_path: Path):
    path = tmp_path / "fares.csv"
    rows = ["station,second_class,first_class"]
    rows += [f"Station {index},{index * 5},{index * 50}" for index in range(1, 31)]
    path.write_text("\n".join(rows), encoding="utf-8")

    documents = load_document(path, tmp_path)

    assert len(documents) == 2
    assert "station: Station 1" in documents[0].text
    assert documents[1].metadata["row_start"] == 27


def test_skips_empty_and_ignores_unsupported(tmp_path: Path):
    (tmp_path / "empty.md").write_text("   \n", encoding="utf-8")
    (tmp_path / "image.png").write_bytes(b"\x89PNG")

    assert [path.name for path in discover_files(tmp_path)] == ["empty.md"]
    documents, skipped = load_corpus(tmp_path)
    assert documents == []
    assert len(skipped) == 1
    assert "no extractable text" in skipped[0]


def test_doc_type_inference_from_filename():
    assert infer_doc_type(Path("season_pass_rules.md")) == "passes"
    assert infer_doc_type(Path("refund_and_cancellation.md")) == "refunds"
    assert infer_doc_type(Path("timetable_2026.pdf")) == "timings"
    assert infer_doc_type(Path("random_notes.md")) == "general"


def test_counts_supported_files(tmp_path: Path):
    (tmp_path / "a.md").write_text("a", encoding="utf-8")
    (tmp_path / "b.pdf").write_bytes(b"")
    (tmp_path / "c.docx").write_bytes(b"")

    assert count_supported_files(tmp_path) == 2
