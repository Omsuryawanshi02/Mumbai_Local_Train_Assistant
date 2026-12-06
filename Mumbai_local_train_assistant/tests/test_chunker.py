from __future__ import annotations

from app.rag.chunker import split_document
from app.rag.loaders import LoadedDocument

DOCUMENT = """# Mumbai Suburban Railway Network

Mumbai's suburban railway is operated mainly by Central Railway and Western
Railway. The network serves Mumbai and the wider metropolitan region.

Central Main Line

The Central Main Line connects CSMT with Dadar, Kurla, Ghatkopar, Thane and
Kalyan. Beyond Kalyan, services continue towards Kasara and Khopoli.

Tickets and Booking

Unreserved journey tickets

Passengers generally require a valid ticket or pass for the journey, route and
class. Unreserved tickets may be purchased through authorised counters.

Season Tickets and Passes

A suburban season ticket is a travel entitlement for repeated journeys over a
specified route, class and validity period.
"""


def _document(text: str = DOCUMENT) -> LoadedDocument:
    return LoadedDocument(
        source="reference.md",
        title="Mumbai Local Reference",
        text=text,
        doc_type="general",
    )


def test_chunks_keep_section_metadata():
    chunks = split_document(_document(), chunk_size=300, overlap=60)

    assert chunks
    assert all(chunk.text.strip() for chunk in chunks)
    assert all(chunk.metadata["source"] == "reference.md" for chunk in chunks)
    assert any(chunk.metadata["section"] == "Central Main Line" for chunk in chunks)
    assert any(chunk.metadata["section"] == "Tickets and Booking" for chunk in chunks)


def test_chunks_respect_size_and_overlap():
    body = " ".join(
        f"Sentence {index} about Mumbai local trains, passes and refund rules."
        for index in range(1, 40)
    )
    chunks = split_document(_document(body), chunk_size=300, overlap=60)

    assert len(chunks) > 2
    assert all(len(chunk.text) <= 300 for chunk in chunks)
    assert any(
        chunks[index].text[-30:] in chunks[index + 1].text
        for index in range(len(chunks) - 1)
    )


def test_chunk_ids_are_stable_and_unique():
    first = split_document(_document(), chunk_size=250, overlap=50)
    second = split_document(_document(), chunk_size=250, overlap=50)

    assert [chunk.id for chunk in first] == [chunk.id for chunk in second]
    assert len({chunk.id for chunk in first}) == len(first)


def test_long_paragraph_is_hard_split():
    paragraph = " ".join(["The timetable must be verified before travel."] * 40)
    chunks = split_document(_document(paragraph), chunk_size=250, overlap=40)

    assert len(chunks) > 1
    assert all(len(chunk.text) <= 250 for chunk in chunks)


def test_page_metadata_is_preserved():
    document = LoadedDocument(
        source="timetable.pdf",
        title="Timetable",
        text="# Up trains\n\nVirar 22:55, Nalla Sopara 23:01.",
        doc_type="timings",
        page=2,
    )
    chunks = split_document(document, chunk_size=300, overlap=40)

    assert chunks[0].metadata["page"] == 2
    assert chunks[0].metadata["doc_type"] == "timings"


def test_invalid_sizes_raise():
    import pytest

    with pytest.raises(ValueError):
        split_document(_document(), chunk_size=100, overlap=10)
    with pytest.raises(ValueError):
        split_document(_document(), chunk_size=300, overlap=300)
