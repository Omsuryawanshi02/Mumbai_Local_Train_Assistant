from __future__ import annotations

import pytest

from app.errors import UpstreamServiceError
from app.rag.vectorstore import VectorStore


class _FakeIndex:
    def __init__(self, delete_error: Exception | None = None) -> None:
        self.delete_error = delete_error
        self.deleted: list[dict] = []

    def delete(self, **kwargs):
        if self.delete_error:
            raise self.delete_error
        self.deleted.append(kwargs)


def test_delete_all_tolerates_missing_namespace(settings):
    store = VectorStore(settings)
    store._index = _FakeIndex(Exception("[404] Namespace not found"))

    store.delete_all()  # must not raise


def test_delete_all_propagates_other_errors(settings):
    store = VectorStore(settings)
    store._index = _FakeIndex(Exception("403 permission denied"))

    with pytest.raises(UpstreamServiceError):
        store.delete_all()


def test_delete_all_passes_namespace(settings):
    store = VectorStore(settings)
    fake = _FakeIndex()
    store._index = fake

    store.delete_all()

    assert fake.deleted == [
        {"delete_all": True, "namespace": settings.pinecone_namespace}
    ]
