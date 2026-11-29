# Mental Health Navigator

A locally runnable web prototype with an HTML/CSS/JavaScript front end and FastAPI
back end. It retrieves educational passages from
*Starting a Conversation About Mental Health: Foundational Training for Students* and
uses the configured Groq API to phrase an answer. It is an information
navigator, not diagnosis, psychotherapy, treatment, or emergency response.

## Requirements

- Python 3.11 (or a compatible Python 3 version supported by the installed packages).
- A Groq API key and generation model are needed for generated answers. Retrieval
  and PDF indexing can run completely locally without an API.
- `EMBEDDING_PROVIDER=local` uses a lightweight 1024-dimensional local character/word
  feature-hash embedding. It does not download a model or send text to an embedding API.
  Set `EMBEDDING_PROVIDER=gemini` only if you explicitly want Gemini embeddings.

## Windows PowerShell setup

Run from the project root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks virtual-environment activation, either allow scripts for this
PowerShell process (`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`) or
run the environment's executable directly, for example
`.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.

## Source PDF

The project workspace may already contain the source PDF in `data\`. The app uses
`data\mental_health_book.pdf` when present; otherwise it uses the only `*.pdf` in
`data\`. If there are multiple PDFs, set `PDF_PATH` in `.env`.

If you need to download the book manually, use the official BCcampus page:
<https://opentextbc.ca/studentmentalhealth/>. Download the book PDF from that page and
place it at `data\mental_health_book.pdf`. Do not replace or edit the original source
without a reason. The project does not perform OCR.

Inspect extracted content and page numbers before indexing:

```powershell
python scripts/inspect_pdf.py
```

The script reports total pages and extracted characters, pages with little/no text, and
any extraction errors. It records printed source page labels when they can be extracted
from the book footer, and interpolates gaps between consistent numbered footer
anchors, alongside physical PDF page positions. It writes
`storage\extraction_report.json` and
`storage\extracted_text.jsonl`. A page with no text may be scanned or image-heavy; OCR
is not automatic. Review the source page or choose an appropriate local OCR workflow
only if needed.

## Configure Groq locally

If you do not already have a local `.env`, create one from the example. This does not
overwrite an existing `.env`:

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Set `GROQ_API_KEY` to your Groq key in `.env`; keep the configured `GROQ_MODEL` or choose a
chat model available to your Groq account. The default is `openai/gpt-oss-120b`.
The `.env.example` key is a placeholder. Do not paste keys into source files, issue
trackers, or chat logs. `EMBEDDING_PROVIDER=local` is the default; the book index and
query embeddings are computed locally and do not require an embedding API key. If you
explicitly choose `EMBEDDING_PROVIDER=gemini`, set `GEMINI_API_KEY` and
`GEMINI_EMBEDDING_MODEL` too.

See Groq's [supported models](https://console.groq.com/docs/models) for current
availability and pricing.

## Build and run

Build or refresh the local source index when it is missing or stale:

```powershell
python scripts/build_index.py
```

The source PDF is included in this repository at
`data\mental_health_book.pdf`, so the source and retrieval index do not depend on a
file that exists only on a teammate's laptop.

Start the backend in the first PowerShell terminal:

```powershell
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/` for the complete web application. The HTML/JavaScript
front end calls the same FastAPI service for questions, answer controls, and feedback.
Check backend readiness at `http://127.0.0.1:8000/health` and open its interactive
API page at `http://127.0.0.1:8000/docs`. The service listens on loopback by default;
do not expose it to a public network without adding appropriate authentication and
deployment safeguards. Set `BACKEND_URL` in the local environment if the API uses
a different address.

The index is stored locally in `storage\index.json`; inspectable chunks are written to
`storage\chunks.jsonl`. The index includes the source PDF hash and embedding
configuration. Rebuild it after changing the source, chunking settings, or embedding
provider. The application refuses a stale or malformed index rather than silently
using it.

Set `RETRIEVAL_TOP_K`, `RETRIEVAL_MIN_SIMILARITY`, `CHUNK_SIZE_CHARS`, and
`CHUNK_OVERLAP_CHARS` in `.env` to tune retrieval and chunking. The local embedding
uses deterministic word, adjacent-word, and character features. Similarity scores are
ranking aids, not probabilities. Evaluate retrieval against the actual book before
relying on it.

## Clarifying questions and readable answers

Before answering a normal question, the assistant asks one relevant follow-up question
to understand the user's focus. For personal situations, it responds warmly and asks
one question at a time, up to three before giving a source-supported answer. It avoids
asking for names, contact details, diagnoses, or traumatic details. If the local search
finds no passages, it can still ask a clarification; after the user replies, it retries
search with an English query prepared by Groq. If the book still does not support an
answer, the assistant says so rather than inventing one. Responses follow the user's
language and use simple wording and short sentences. Reading-friendly answer styling is
enabled by default; open the `Aa` accessibility settings to adjust it or change the text
size.

## Tests

```powershell
pytest -q
```

Tests use temporary PDFs and local embeddings. They do not call Groq or require an
API key.

## Privacy, feedback, and safety

PDF extraction, chunks, the saved index, and cosine retrieval run on this computer.
For generated answers, the latest question, recent messages from that chat, its visible
summary, and retrieved excerpts are sent to the configured Groq API. When a follow-up
or answer control has no local search matches, recent user messages may also be sent to
Groq to prepare an English search query for a second local search. Chat history is kept
in browser `sessionStorage` per tab, separated by chat, and cleared when the tab closes;
it is not stored by this backend. Review Groq's applicable terms/privacy settings before
use, and avoid entering identifying or sensitive details. Safety-routed urgent questions
do not get sent to Groq. Common English and Arabic safety phrases are routed locally;
phrase matching does not cover every dialect, spelling, or risk situation. The app does
not monitor users or contact emergency services.

Feedback is stored in `storage\feedback.csv` with a UTC timestamp, random anonymous
session identifier, feedback category, generic technical label, and any reason entered
for negative feedback or issue reports. The question text is not stored. Reasons stay
on this computer; do not include identifying or private health details. Use the app's
delete button or delete that specific file to remove feedback. The local index and
extraction artifacts can be removed and regenerated; do not
distribute those artifacts without reviewing their contents.

## Attribution and license

Primary source: **UBC Student Health and Wellbeing Staff, Jewell Gillies, Barbara
Johnston, Liz Warwick, Dagmar Devine, Jenny Guild, Arica Hsu, Hamza Islam, Mehakpreet
Kaur, Malena Mokhovikova, Jackson Mackenzie Nicholls, and Calla Smith. (2021).
_Starting a conversation about mental health: Foundational training for students_.
BCcampus.** <https://opentextbc.ca/studentmentalhealth/>

The official BCcampus book page identifies the book content as available under the
[Creative Commons Attribution 4.0 International license (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
Attribution should be retained when reusing or redistributing book material. The book
page separately credits its cover image to Leo Rivas via Unsplash; that third-party
image is governed by the [Unsplash License](https://unsplash.com/license), not assumed
to be covered by the book's CC BY license. The project includes the official book PDF
in `data\mental_health_book.pdf` and retains its attribution.

## Evaluation

See [EVALUATION.md](EVALUATION.md) for the initial plan and
[docs/evaluation_methodology.md](docs/evaluation_methodology.md) for the Week 4
20-question evaluation dataset, metrics, and Windows commands. Run retrieval evaluation
with `python -m evaluation.run_evaluation`; generated answer evaluation is an explicit
opt-in via `--generate` because it sends test prompts and excerpts to Groq and may
use quota. Run deterministic safety-routing checks with
`python -m evaluation.run_safety_tests`. After human annotation, recalculate metrics
with `python -m evaluation.score_results <results.csv-or-json>`. Reports are timestamped
in `evaluation/results/` and excluded from Git. The user test template is
`evaluation/user_testing_template.csv`; no participant outcomes are pre-populated.
Targets remain proposed until real review/testing confirms them.

## Week 5 design notes

See [the conversation flow](docs/conversation_flow.md),
[system architecture](docs/system_architecture.md), and
[Shneiderman's Eight Golden Rules checklist](docs/shneiderman_golden_rules.md).
The [Gemini backend demonstration report](docs/gemini_backend_demo.md) records the
previous successful generation call and includes instructions for demonstrating the
local HTTP API. The source PDF and Gemini index were previously validated, and human
review of the recorded response is still pending.

## Troubleshooting

- **Missing PDF:** place it at `data\mental_health_book.pdf`, or set `PDF_PATH`.
- **No extracted text:** inspect `storage\extraction_report.json`; scan-only pages
  require a deliberate OCR process outside this prototype.
- **Index missing/stale:** run `python scripts/build_index.py` again.
- **Embedding dimension/configuration error:** use the same `EMBEDDING_PROVIDER` and
  model configuration for indexing and app startup, then rebuild the index.
- **Missing key/model:** set `GROQ_API_KEY` and `GROQ_MODEL` in local `.env`. Never
  commit `.env`.
- **Groq rate limit/network/API error:** wait, check account access and model
  availability, then retry. The app reports the failure rather than fabricating an
  answer.
- **Unsupported question:** retrieval may return no sufficiently relevant passage;
  rephrase it or consult an appropriate qualified professional or official resource.

## What this system does not do

- It does not diagnose, prescribe, recommend medication, provide psychotherapy,
  or replace a qualified professional.
- It does not monitor a user, contact emergency services, or guarantee crisis
  detection or clinical safety.
- It does not guarantee that generated answers are correct; source passages,
  limitations, and answer controls remain visible.

## Week 8–9 checkpoint

- The prototype runs locally from this repository using the setup above; generated answers use Groq model `openai/gpt-oss-120b` and require `GROQ_API_KEY` in the local `.env` file.
- The bilingual Safety feature is live in the app; the screenshot below shows a treatment request and its Arabic safety response.

![Bilingual Safety feature running in the app](<deliverables/Week 8-9/Navigator Team_W8-9_Safety_01_Arabic.png>)
