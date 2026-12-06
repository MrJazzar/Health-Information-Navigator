# Mental Health Navigator

Mental Health Navigator is a local, safety-first prototype for exploring general
student mental-health and wellbeing information. It combines a FastAPI backend,
a plain HTML/CSS/JavaScript interface, local PDF retrieval, optional Groq answer
generation, verified source citations, and an offline-safe local index.

> This project provides educational information, not diagnosis, psychotherapy,
> medication guidance, treatment, or emergency response. For immediate danger,
> contact local emergency services.

## Features

- Source-grounded answers with citations to the retrieved book page
- Arabic and English safety routing with local, private responses
- One-at-a-time clarifying questions for ambiguous or personal questions
- Simplify, alternative, source-inspection, copy, and feedback controls
- Browser-tab chat memory with separate conversations
- Reading-friendly text size and spacing controls
- Local PDF extraction, chunking, embedding, cosine retrieval, and feedback
- Optional Gemini embeddings and Groq answer generation
- Deterministic retrieval and safety evaluation scripts

## Tech stack

- Python 3.11
- FastAPI and Uvicorn
- Groq SDK for answer generation
- Optional Google Gen AI SDK for Gemini embeddings
- pypdf for local PDF text extraction
- NumPy for vector ranking
- HTML, CSS, and JavaScript
- pytest for tests

## Project layout

```text
api.py                 FastAPI application and HTTP endpoints
app.py                 Local Uvicorn launcher
config.py              Environment-backed configuration
src/                    Retrieval, generation, safety, and feedback modules
scripts/               PDF indexing and inspection tools
web/                   Browser interface
tests/                 Automated test suite
evaluation/            Retrieval, safety, metrics, and human-review tools
docs/                  Architecture and project-design documentation
deliverables/          Week deliverables and evidence
data/                  Source PDF
storage/               Generated index and extraction artifacts
```

## Requirements

- Windows 10/11 or another system supported by Python 3.11
- Python 3.11
- Internet access only if Groq or Gemini is used
- A Groq API key for generated answers

The default embedding provider is local and offline. It uses deterministic
word, adjacent-word, and character feature hashing. Gemini embeddings are
optional and require their own API key.

## Windows setup

Run these commands from the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks virtual-environment activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Alternatively, run the environment executables directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

## Configuration

Create the local environment file:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

The following settings are available:

| Variable | Default | Purpose |
|---|---:|---|
| `GROQ_API_KEY` | empty | Required for generated answers |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq chat model |
| `EMBEDDING_PROVIDER` | `local` | `local` or `gemini` |
| `GEMINI_API_KEY` | empty | Required only for Gemini embeddings |
| `GEMINI_EMBEDDING_MODEL` | empty | Required only for Gemini embeddings |
| `PDF_PATH` | automatic | Optional explicit source-PDF path |
| `RETRIEVAL_TOP_K` | `3` | Maximum number of passages |
| `RETRIEVAL_MIN_SIMILARITY` | `0.08` local / `0.62` Gemini | Retrieval threshold |
| `CHUNK_SIZE_CHARS` | `2600` | Chunk size |
| `CHUNK_OVERLAP_CHARS` | `400` | Overlap between chunks |

Do not commit `.env`. It is excluded by `.gitignore`. Check model availability
and pricing in the provider's current account documentation before use.

### Groq

Set both values in `.env`:

```dotenv
GROQ_API_KEY=replace_with_your_key
GROQ_MODEL=openai/gpt-oss-120b
EMBEDDING_PROVIDER=local
```

### Optional Gemini embeddings

```dotenv
EMBEDDING_PROVIDER=gemini
GEMINI_API_KEY=replace_with_your_key
GEMINI_EMBEDDING_MODEL=replace_with_a_supported_model_name
```

The index must be rebuilt whenever the PDF, chunk settings, or embedding provider
changes.

## Source PDF and index

The source PDF is expected at `data\mental_health_book.pdf`. If it is missing,
place an official copy there or set `PDF_PATH` in `.env`.

Inspect extraction quality first:

```powershell
python scripts/inspect_pdf.py
```

This writes `storage\extraction_report.json` and
`storage\extracted_text.jsonl`. It does not run OCR.

Build or refresh the retrieval index:

```powershell
python scripts/build_index.py
```

Generated files include:

- `storage\index.json`: validated source hash, provider, and vectors
- `storage\chunks.jsonl`: inspectable chunks and page metadata
- `storage\extraction_report.json`: extraction diagnostics
- `storage\extracted_text.jsonl`: extracted text

The application rejects a stale or malformed index instead of using it silently.

## Run locally

Start the complete application:

```powershell
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Or use:

```powershell
python app.py
```

Open:

- Application: <http://127.0.0.1:8000/>
- Health check: <http://127.0.0.1:8000/health>
- Interactive API: <http://127.0.0.1:8000/docs>

The server is intentionally bound to loopback. Do not expose it publicly without
authentication and additional privacy, abuse, and deployment safeguards.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Readiness check |
| `GET` | `/docs` | Interactive API documentation |
| `POST` | `/api/ask` | Ask a question or continue a chat |
| `POST` | `/api/action` | Simplify an answer or suggest an alternative |
| `POST` | `/api/feedback` | Save a feedback category and optional reason |
| `POST` | `/api/feedback/delete` | Delete the local feedback file |

Example request:

```powershell
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/api/ask `
  -ContentType 'application/json' `
  -Body '{"question":"How can I support a stressed friend?"}'
```

Safety-routed questions are answered locally and are not sent to Groq. Normal
questions and retrieved passages may be sent to Groq for answer generation.

## Tests

```powershell
python -m pytest -q
```

Tests use temporary files and local embeddings. They do not require a Groq key.

GitHub Actions also runs the test suite on every push and pull request.

## Evaluation

Run retrieval and deterministic evaluation:

```powershell
python -m evaluation.run_evaluation
python -m evaluation.run_safety_tests
```

Generate-model evaluation is opt-in because it sends fictional prompts and
retrieved excerpts to Groq:

```powershell
python -m evaluation.run_evaluation --generate
```

You can limit generated-answer evaluation to selected questions:

```powershell
python -m evaluation.run_evaluation --generate --question-ids MHN-01,MHN-02,MHN-20
```

Timestamped reports are written to `evaluation/results/`, while raw reports are
ignored by Git. Human review fields can be added after annotation.

See:

- [EVALUATION.md](EVALUATION.md)
- [evaluation methodology](docs/evaluation_methodology.md)
- [system architecture](docs/system_architecture.md)
- [conversation flow](docs/conversation_flow.md)
- [safety test plan](docs/safety_test_plan.md)

Targets are proposals, not verified achievements, until human reviewers collect
and report real results.

## Privacy and safety

- PDF extraction, chunks, local retrieval, and feedback are handled on the user's
  computer.
- Chat history is stored in browser `sessionStorage`, separated by chat, and
  clears when the browser tab closes.
- Normal questions may send the latest question, recent chat context, a visible
  summary, and retrieved excerpts to Groq.
- Safety-routed urgent or high-risk questions do not use Groq.
- Feedback stores a UTC timestamp, random anonymous session ID, category,
  generic technical label, and optional reason. It does not store the question
  text.
- Do not enter names, diagnoses, private medical records, or traumatic details.
- Pattern-based safety routing is not comprehensive and cannot guarantee crisis
  detection or clinical safety.

Use the application's delete controls or remove `storage\feedback.csv` to clear
feedback. Rebuildable index and extraction files can be deleted and regenerated.

## Attribution and licensing

Primary source:

**UBC Student Health and Wellbeing Staff, Jewell Gillies, Barbara Johnston,
Liz Warwick, Dagmar Devine, Jenny Guild, Arica Hsu, Hamza Islam, Mehakpreet
Kaur, Malena Mokhovikova, Jackson Mackenzie Nicholls, and Calla Smith (2021),
_Starting a Conversation About Mental Health: Foundational Training for
Students_, BCcampus.**

Official source: <https://opentextbc.ca/studentmentalhealth/>

The book is described by BCcampus as available under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Preserve attribution
and the license link when reusing the book content. The cover image has separate
credits and may be governed by the
[Unsplash License](https://unsplash.com/license).

No project license is claimed in this README unless the repository maintainer
adds a license file.

## Troubleshooting

| Problem | Resolution |
|---|---|
| Missing PDF | Put it at `data\mental_health_book.pdf` or set `PDF_PATH` |
| No extracted text | Inspect the extraction report; scanned pages may need OCR |
| Missing index | Run `python scripts/build_index.py` |
| Stale index | Rebuild after changing PDF, embedding provider, or chunk settings |
| Missing Groq key | Set `GROQ_API_KEY` and `GROQ_MODEL` in local `.env` |
| Groq error | Check key, model availability, account access, and quota |
| Retrieval misses a question | Rephrase it or reduce the similarity threshold cautiously |
| Test packages missing | Run `python -m pip install -r requirements.txt` |

## GitHub upload checklist

Before pushing:

1. Confirm `.env` is not tracked.
2. Confirm no API key or credential appears in source or documentation.
3. Run `python -m pytest -q`.
4. Run `git --no-pager status --short`.
5. Review the PDF and its attribution/license.
6. Review `storage\feedback.csv` and remove any real feedback before publishing.
7. Keep generated reports outside Git unless intentional and reviewer-approved.
8. Do not claim that this prototype is clinically validated or an emergency service.
