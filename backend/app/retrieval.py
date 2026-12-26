"""Combine lexical and semantic rankings for small, single-process policy libraries."""
from functools import lru_cache
from threading import Lock

from .library import keyword_search

MODEL = "BAAI/bge-small-en-v1.5"
MIN_SIMILARITY = 0.60
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class SemanticSearchUnavailable(RuntimeError):
    pass


class Encoder:
    def __init__(self):
        from fastembed import TextEmbedding

        self.model = TextEmbedding(model_name=MODEL, threads=2)

    @lru_cache(maxsize=2048)
    def passage(self, text):
        return next(self.model.embed([text]))

    def query(self, text):
        return next(self.model.embed([QUERY_PREFIX + text]))


class HybridSearch:
    def __init__(self, encoder_factory=Encoder):
        self.encoder_factory = encoder_factory
        self.encoder = None
        self.lock = Lock()

    def __call__(self, db, ticket):
        lexical = keyword_search(db, ticket)
        passages = [dict(row) for row in db.execute(
            "SELECT rowid AS id, title, section, excerpt FROM passages ORDER BY rowid"
        )]
        if not passages or not ticket.strip():
            return lexical
        try:
            with self.lock:
                if self.encoder is None:
                    self.encoder = self.encoder_factory()
                query = self.encoder.query(ticket)
                semantic = []
                for row in passages:
                    text = "\n".join(row[key] for key in ("title", "section", "excerpt"))
                    # BGE returns unit-length vectors, so their dot product is cosine similarity.
                    score = float(self.encoder.passage(text) @ query)
                    if score >= MIN_SIMILARITY:
                        semantic.append((score, row))
        except Exception as error:
            raise SemanticSearchUnavailable(
                "Semantic search is unavailable. Check the optional dependencies and model download, "
                "or set RETRIEVAL_MODE=keyword and restart."
            ) from error

        semantic.sort(key=lambda item: -item[0])
        rankings = [("keyword", lexical), ("semantic", [row for _, row in semantic[:5]])]
        combined = {}
        for method, rows in rankings:
            for rank, row in enumerate(rows, start=1):
                entry = combined.setdefault(row["id"], {**row, "methods": [], "score": 0.0})
                entry["methods"].append(method)
                entry["score"] += 1 / (60 + rank)
        return sorted(combined.values(), key=lambda row: -row["score"])[:5]


def select_search(mode):
    if mode == "keyword":
        return keyword_search
    if mode == "hybrid":
        return HybridSearch()
    raise ValueError("RETRIEVAL_MODE must be keyword or hybrid.")
