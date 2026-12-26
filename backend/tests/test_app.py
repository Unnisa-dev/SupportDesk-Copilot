import httpx
from fastapi.testclient import TestClient

from backend.app import ai
from backend.app.ai import ModelResult, ProviderError
from backend.app.main import create_app

TICKET = {"ticket": "My annual subscription renewed five days ago. Can I get a refund?"}


def client(tmp_path, provider):
    return TestClient(create_app(tmp_path / "test.sqlite3", provider, serve_frontend=False))


def supported_reply(_ticket, sources):
    annual = next(source for source in sources if "Annual" in source["title"])
    return ModelResult(status="draft", reply="You can request a refund.", source_ids=[annual["id"]], note="")


def test_document_replacement_updates_search(tmp_path):
    with client(tmp_path, supported_reply) as app:
        uploaded = app.post("/api/documents", files={"file": ("delivery.md", b"# Delivery\nHummingbirds ferry packages.")})
        assert uploaded.status_code == 201
        document_id = uploaded.json()["id"]
        matches = app.post("/api/search", json={"ticket": "Hummingbirds"}).json()
        assert matches[0]["section"] == "Delivery"

        replaced = app.put(f"/api/documents/{document_id}", files={"file": ("freight.txt", b"Freight ships on Tuesdays.")})
        assert replaced.status_code == 200
        assert app.post("/api/search", json={"ticket": "Hummingbirds"}).json() == []
        assert app.post("/api/search", json={"ticket": "Freight"}).json()[0]["title"] == "freight"


def test_grounded_draft_and_edit_round_trip(tmp_path):
    with client(tmp_path, supported_reply) as app:
        response = app.post("/api/drafts", json=TICKET)
        assert response.status_code == 201
        record = response.json()
        assert record["status"] == "draft"
        assert record["sources"][0]["title"] == "Annual subscription policy"

        updated = app.patch(f"/api/drafts/{record['id']}", json={"reply": "Please confirm your renewal date."})
        assert updated.status_code == 200
        assert app.get("/api/drafts").json()[0]["status"] == "saved"
        assert app.get(f"/api/drafts/{record['id']}").json() == updated.json()


def test_no_match_skips_ai_and_creates_manual_review(tmp_path):
    def unexpected_call(*_):
        raise AssertionError("The model should be skipped for an empty search.")

    with client(tmp_path, unexpected_call) as app:
        record = app.post("/api/drafts", json={"ticket": "Peregrine telescope?"}).json()
        assert record["status"] == "manual_review"
        assert record["reply"] == ""
        assert record["sources"] == []


def test_insufficient_evidence_routes_to_review(tmp_path):
    def no_coverage(*_):
        return ModelResult(status="manual_review", reply="", source_ids=[], note="Policy excludes this purchase channel.")

    with client(tmp_path, no_coverage) as app:
        record = app.post("/api/drafts", json=TICKET).json()
        assert record["status"] == "manual_review"
        assert "purchase channel" in record["note"]
        assert record["sources"]


def test_invalid_citation_never_becomes_a_draft(tmp_path):
    def bad_source(*_):
        return ModelResult(status="draft", reply="Unsupported text", source_ids=[9999], note="")

    with client(tmp_path, bad_source) as app:
        record = app.post("/api/drafts", json=TICKET).json()
        assert record["status"] == "manual_review"
        assert record["reply"] == ""


def test_provider_failure_does_not_save_a_draft(tmp_path):
    def unavailable(*_):
        raise ProviderError("Provider unavailable.")

    with client(tmp_path, unavailable) as app:
        response = app.post("/api/drafts", json=TICKET)
        assert response.status_code == 503
        assert response.json()["detail"] == "Provider unavailable."
        assert app.get("/api/drafts").json() == []


def test_upload_and_ticket_validation(tmp_path):
    with client(tmp_path, supported_reply) as app:
        assert app.post("/api/drafts", json={"ticket": "  "}).status_code == 422
        assert app.post("/api/documents", files={"file": ("bad.pdf", b"text")}).status_code == 415
        assert app.post("/api/documents", files={"file": ("bad.md", b"# Heading only")}).status_code == 422
        assert app.post("/api/documents", files={"file": ("big.txt", b"a" * 250001)}).status_code == 413


def test_provider_uses_server_configuration_and_parses_json(monkeypatch):
    monkeypatch.setenv("AI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("AI_MODEL", "test-model")
    monkeypatch.setenv("AI_API_KEY", "test-key")

    def respond(url, *, headers, json, timeout):
        assert url == "https://example.test/v1/chat/completions"
        assert headers["Authorization"] == "Bearer test-key"
        assert json["model"] == "test-model"
        assert "refund" in json["messages"][1]["content"]
        assert timeout == 30
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content":
                '{"status":"draft","reply":"Here is the policy.","source_ids":[2],"note":""}'
            }}]},
        )

    monkeypatch.setattr(ai.httpx, "post", respond)
    assert ai.generate("Can I receive a refund?", [{"id": 2}]).source_ids == [2]
