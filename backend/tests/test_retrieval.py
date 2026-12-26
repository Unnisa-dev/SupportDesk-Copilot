from backend.app.library import connect, initialize, store_document
from backend.app.retrieval import HybridSearch


class Vector:
    def __init__(self, value):
        self.value = value

    def __matmul__(self, other):
        return self.value * other.value


class StubEncoder:
    def query(self, text):
        return Vector(1.0)

    def passage(self, text):
        return Vector(0.90 if "Invoice guide" in text else 0.1)


def test_hybrid_fuses_matches_and_uses_current_passages(tmp_path):
    path = tmp_path / "search.db"
    initialize(path)
    search = HybridSearch(StubEncoder)
    with connect(path) as db:
        cited = search(db, "invoices")[0]
        assert cited["methods"] == ["keyword", "semantic"]
        assert search(db, "receipts")[0]["methods"] == ["semantic"]
        document_id = db.execute("SELECT id FROM documents WHERE title='Invoice guide'").fetchone()[0]
        store_document(db, "Tax form", "New unrelated content.", document_id)
        assert search(db, "receipts") == []
