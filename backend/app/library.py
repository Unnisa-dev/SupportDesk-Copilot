import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .demo import POLICIES

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS passages
USING fts5(document_id UNINDEXED, title, section, excerpt, tokenize='porter unicode61');
CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY,
    ticket TEXT NOT NULL,
    reply TEXT NOT NULL,
    sources TEXT NOT NULL,
    status TEXT NOT NULL,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY);
"""

STOPWORDS = set("""
a an and are as at be been but by can could did do does for from had has have
hello help hi how i if in is it its me my of on or our please should so than
that the their them then there these they this to us was we were what when
where which who will with would you your customer agent wants need request
""".split())


@contextmanager
def connect(path: Path):
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        with db:
            yield db


def sections(body: str):
    heading = "General"
    buffer = []
    for line in body.splitlines():
        match = re.match(r"^#{1,6}\s+(.+)$", line)
        if match and re.search(r"\w", match[1]):
            if any(buffer):
                yield heading, " ".join(buffer)
            heading, buffer = match[1].strip(), []
        elif line.strip():
            buffer.append(line.strip())
    if any(buffer):
        yield heading, " ".join(buffer)


def index_document(db, document_id: int, title: str, body: str):
    for heading, text in sections(body):
        words = text.split()
        for start in range(0, len(words), 160):
            excerpt = " ".join(words[start:start + 180])
            db.execute(
                "INSERT INTO passages(document_id, title, section, excerpt) VALUES (?, ?, ?, ?)",
                (document_id, title, heading, excerpt),
            )


def store_document(db, title: str, body: str, document_id: int | None = None):
    if document_id is None:
        document_id = db.execute(
            "INSERT INTO documents(title, body) VALUES (?, ?)", (title, body)
        ).lastrowid
    else:
        updated = db.execute(
            "UPDATE documents SET title = ?, body = ? WHERE id = ?", (title, body, document_id)
        )
        if not updated.rowcount:
            return None
        db.execute("DELETE FROM passages WHERE document_id = ?", (document_id,))
    index_document(db, document_id, title, body)
    return document_id


def initialize(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        db.executescript(SCHEMA)
        seeded = db.execute("INSERT OR IGNORE INTO settings VALUES ('seeded')")
        if seeded.rowcount:
            for title, body in POLICIES.items():
                store_document(db, title, body)


def keyword_search(db, ticket: str):
    terms = dict.fromkeys(
        word for word in re.findall(r"[^\W_]+", ticket.lower())
        if len(word) > 2 and word not in STOPWORDS
    )
    if not terms:
        return []
    query = " OR ".join(f'"{word}"' for word in list(terms)[:30])
    rows = db.execute(
        """SELECT rowid AS id, title, section, excerpt
           FROM passages WHERE passages MATCH ?
           ORDER BY bm25(passages, 0.0, 2.0, 1.4, 1.0), rowid LIMIT 5""",
        (query,),
    )
    return [dict(row) for row in rows]
