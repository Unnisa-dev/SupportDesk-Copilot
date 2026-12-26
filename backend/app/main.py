import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ai import ProviderError, generate
from .library import connect, initialize, sections, store_document

from .retrieval import SemanticSearchUnavailable, select_search

ROOT = Path(__file__).resolve().parents[2]
MAX_UPLOAD = 250_000

load_dotenv(ROOT / ".env")


class Ticket(BaseModel):
    ticket: str = Field(min_length=1, max_length=6000, pattern=r"\S")


class EditedReply(BaseModel):
    reply: str = Field(min_length=1, max_length=8000, pattern=r"\S")


def read_document(file: UploadFile):
    filename = Path(file.filename or "")
    if filename.suffix.lower() not in {".md", ".txt"}:
        raise HTTPException(415, "Upload a Markdown (.md) or plain-text (.txt) file.")
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Each file must be 250 KB or smaller.")
    try:
        body = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(422, "Save the document as UTF-8 text and upload it again.") from error
    if "\x00" in body or not any(re.search(r"\w", text) for _, text in sections(body)):
        raise HTTPException(422, "The document must contain policy text.")
    return filename.stem[:150], body


def create_app(db_path: Path | None = None, provider=generate, serve_frontend: bool = True):
    retrieve = select_search(os.getenv("RETRIEVAL_MODE", "keyword"))
    path = db_path or Path(os.getenv("DATABASE_PATH", ROOT / "data/supportdesk.sqlite3"))

    @asynccontextmanager
    async def lifespan(_app):
        initialize(path)
        yield

    app = FastAPI(title="SupportDesk Copilot", lifespan=lifespan)

    @app.exception_handler(SemanticSearchUnavailable)
    async def unavailable(_request, error):
        return JSONResponse({"detail": str(error)}, status_code=503)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/documents")
    def documents():
        with connect(path) as db:
            rows = db.execute("SELECT id, title FROM documents ORDER BY id")
            return [dict(row) for row in rows]

    @app.post("/api/documents", status_code=201)
    def upload(file: UploadFile = File()):
        title, body = read_document(file)
        with connect(path) as db:
            document_id = store_document(db, title, body)
        return {"id": document_id, "title": title}

    @app.put("/api/documents/{document_id}")
    def replace(document_id: int, file: UploadFile = File()):
        title, body = read_document(file)
        with connect(path) as db:
            if store_document(db, title, body, document_id) is None:
                raise HTTPException(404, "Document does not exist.")
        return {"id": document_id, "title": title}

    @app.post("/api/search")
    def search(payload: Ticket):
        with connect(path) as db:
            return retrieve(db, payload.ticket)

    @app.post("/api/drafts", status_code=201)
    def draft(payload: Ticket):
        ticket = payload.ticket.strip()
        with connect(path) as db:
            sources = retrieve(db, ticket)
        status, reply = "manual_review", ""
        note = "No relevant policy passages were found."
        if sources:
            try:
                result = provider(ticket, sources)
            except ProviderError as error:
                raise HTTPException(503, str(error)) from error
            by_id = {source["id"]: source for source in sources}
            cited = list(dict.fromkeys(result.source_ids))
            if result.status == "manual_review":
                note = result.note.strip() or "The policy excerpts do not answer this ticket."
            elif result.reply.strip() and cited and all(source_id in by_id for source_id in cited):
                status, reply, note = "draft", result.reply.strip(), ""
                sources = [by_id[source_id] for source_id in cited]
            else:
                note = "The draft could not be verified against its cited policy passages."
        with connect(path) as db:
            cursor = db.execute(
                "INSERT INTO drafts(ticket, reply, sources, status, note) VALUES (?, ?, ?, ?, ?)",
                (ticket, reply, json.dumps(sources), status, note),
            )
            return get_draft(db, cursor.lastrowid)

    @app.get("/api/drafts")
    def history():
        with connect(path) as db:
            rows = db.execute(
                "SELECT id, ticket, status, created_at FROM drafts ORDER BY id DESC LIMIT 100"
            )
            return [dict(row) for row in rows]

    @app.get("/api/drafts/{draft_id}")
    def show(draft_id: int):
        with connect(path) as db:
            return get_draft(db, draft_id)

    @app.patch("/api/drafts/{draft_id}")
    def save(draft_id: int, payload: EditedReply):
        with connect(path) as db:
            updated = db.execute(
                "UPDATE drafts SET reply = ?, status = 'saved' WHERE id = ?",
                (payload.reply.strip(), draft_id),
            )
            if not updated.rowcount:
                raise HTTPException(404, "Draft does not exist.")
            return get_draft(db, draft_id)

    frontend = ROOT / "frontend/dist"
    if serve_frontend and frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


def get_draft(db, draft_id):
    row = db.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Draft does not exist.")
    record = dict(row)
    record["sources"] = json.loads(record["sources"])
    return record


app = create_app()
