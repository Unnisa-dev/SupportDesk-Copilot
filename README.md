# SupportDesk Copilot

SupportDesk Copilot drafts customer support replies from the company’s own policies. An agent can inspect the cited passages, edit or copy the reply, and save it in review history. Tickets with insufficient evidence go to manual review.

This version runs locally as a single-user portfolio demo. The app starts with fictional support policies.

## Stack

- React, Vite, JavaScript, and Tailwind CSS for the interface
- FastAPI and Pydantic for the web API
- SQLite and FTS5 for persistence and ranked keyword search
- A hosted AI model via an OpenAI-compatible chat completions API

## Run locally

Install Python 3.11+ and Node.js 22.12+ or a newer LTS first. From the repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
cp .env.example .env
npm --prefix frontend ci
npm --prefix frontend run build
python -m uvicorn backend.app.main:app --port 8009
```

On Windows PowerShell, use `.venv\Scripts\Activate.ps1` to activate the virtual environment and `Copy-Item .env.example .env` to create the configuration file.

Open <http://127.0.0.1:8009/>. The interactive API docs are at <http://127.0.0.1:8009/docs>. For frontend development, run `npm --prefix frontend run dev` in a second terminal and use the Vite URL it prints. Vite forwards API requests to port 8009.

### Enable AI drafts

Set `AI_BASE_URL`, `AI_MODEL`, and `AI_API_KEY` in the root `.env`, then restart FastAPI. Pick a chat model that supports JSON object responses.

| Provider | Base URL |
| --- | --- |
| Groq | `https://api.groq.com/openai/v1` |
| Grok by xAI | `https://api.x.ai/v1` |
| OpenAI | `https://api.openai.com/v1` |

Check your provider’s current pricing and limits before using it. Groq is the suggested first option for a free-tier demo. Keep real keys in `.env` and use fictional tickets and policies, since the backend sends the relevant text to the provider. Search, document management, and tickets with no searchable matches work without an API key.

## Follow one ticket through the app

1. **Load example** fills in a ticket about an annual subscription renewal. **Search policies** finds relevant refund terms and lets you open the matching passages.
2. **Generate draft** runs the same search and sends the top passages and ticket to the model. The backend accepts a draft only if its cited IDs belong to the retrieved passages.
3. Open the cited passages and check that they support the reply. Edit and save the reply, then reopen it from **Review history**.
4. Try a question outside the knowledge base, such as “Do you calibrate telescopes?” The app routes it to manual review. Search can return a related policy that still fails to answer the question. In that case, the model can flag it for review as well.

## Where to read the code

| File | What to follow |
| --- | --- |
| `frontend/src/main.jsx` | Buttons, API requests, and the three screens |
| `backend/app/main.py` | Upload, search, draft, and history endpoints |
| `backend/app/library.py` | SQLite schema, policy passages, and FTS5 search |
| `backend/app/ai.py` | Hosted API call and model response format |
| `backend/app/demo.py` | Fictional seed policies |

The SQLite file lives at `data/supportdesk.sqlite3`. Set `DATABASE_PATH` to use another file. Draft history stores copies of the passages so saved citations still show the original text after a policy is replaced.

## Verify the app

Run `python -m pytest -q` for backend tests. The tests cover file replacement, search, draft citations, edits, manual review, and provider failures. The provider tests use fixtures and run without an API key. Run `npm --prefix frontend run build` to check the frontend build.

## Hybrid retrieval and evaluation

Enable hybrid search to find policies when customers use different words from the policy author. SQLite FTS5 ranks keyword matches. FastEmbed runs the BGE-small-en-v1.5 text encoder locally with ONNX Runtime to rank passages by semantic similarity. Reciprocal rank fusion combines the two ranked lists. Both Search policies and Generate draft use the selected retrieval mode. Open a source to see which search methods found it.

The hosted chat model still writes the reply. Your existing chat model, provider URL and API key stay in your local configuration. The local encoder downloads on first use and adds no per-query API fee. The first hybrid query also encodes the library; later queries reuse cached passage vectors. This version scans the current passages and is intended for small libraries.

### Windows setup from an existing clone

Stop the server and run the following from the repository root. Use Python 3.12 for the optional ONNX dependencies. If your current virtual environment uses another Python version, the separate environment below lets you keep your working setup.

```powershell
git pull --ff-only origin supportdesk-copilot
py -3.12 -m venv .venv-hybrid
.\.venv-hybrid\Scripts\python.exe -m pip install -r backend/requirements-hybrid.txt
npm --prefix frontend ci
npm --prefix frontend run build
```

In the existing root `.env`, set `RETRIEVAL_MODE=hybrid`. Keep the other entries. Start the app with the new environment:

```powershell
.\.venv-hybrid\Scripts\python.exe -m uvicorn backend.app.main:app --port 8009
```

Try **I need receipts for bookkeeping** in Search policies. Open the invoice guide to see the evidence. To return to the original mode, set `RETRIEVAL_MODE=keyword` and restart.

### Compare retrieval quality

Run the following from the root using the hybrid environment. It creates a temporary database containing the seed policies, runs the same labeled questions through each retriever, and prints the rankings. It works independently of the chat provider.

```powershell
.\.venv-hybrid\Scripts\python.exe -m backend.evaluate --mode both
```

| Demo result | Keyword | Hybrid |
| --- | ---: | ---: |
| Correct policy section ranked first | 5/8 | 7/8 |
| Correct section among the first three | 6/8 | 8/8 |
| Out-of-scope tickets with no retrieved passages | 2/2 | 2/2 |

Hybrid search recovered the invoice guide for “I need receipts for bookkeeping.” It still ranked the monthly refund policy first for “How can I stop automatic yearly billing?” These ten examples test retrieval on the fictional policies. Use a larger set of independently labeled tickets before drawing conclusions about production quality or the accuracy of generated replies.
