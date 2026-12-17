# Multi-Source Scientific Reference Verification System

FastAPI + React application that parses scientific references, verifies them independently against multiple bibliographic sources, compares metadata, preserves evidence, and supports human review for research evaluation.

Current registered sources:

- World Spider Catalog (WSC)
- Google Scholar
- Crossref
- OpenAlex
- DataCite
- Semantic Scholar

    The system is a research beta. It is designed for controlled evaluation and deterministic replay, not yet as a public hosted product.

## Architecture

```text
reference-checker/
├── backend/
│   ├── app/
│   │   ├── api/routes.py                  REST API
│   │   ├── config.py                      env-driven settings
│   │   ├── database.py / models.py        SQLite + SQLAlchemy
│   │   ├── adapters/
│   │   │   ├── registry.py                source registry and adapter factory
│   │   │   ├── scholarly.py               Crossref/OpenAlex/DataCite/Semantic Scholar
│   │   │   ├── replay.py                  deterministic replay adapters
│   │   │   └── factory.py                 compatibility shim
│   │   ├── services/
│   │   │   ├── reference_parser.py        style-agnostic reference extraction
│   │   │   ├── file_import.py             TXT/DOCX/PDF/XLSX/CSV
│   │   │   ├── wsc_client.py              WSC bibliography search
│   │   │   ├── google_scholar_client.py   authorized Scholar access
│   │   │   ├── matching_engine.py         fuzzy matching, evidence and calibration
│   │   │   ├── confidence_calibration.py  runtime Platt calibration loader
│   │   │   ├── report_service.py          JSON/CSV/XLSX exports
│   │   │   ├── duplicate_detector.py      DOI/title/citation duplicate detection
│   │   │   └── verification_service.py    orchestration, progress, cancellation
│   │   └── main.py
│   ├── evaluation/
│   │   ├── run_evaluation.py              deterministic evaluation runner
│   │   ├── prepare_annotation.py          manual label worksheet + merge tool
│   │   ├── calibration.py                 Platt scaling fitter
│   │   └── record_gold_fixtures.py        WSC/Scholar fixture recorder
│   └── tests/
├── evaluation/
│   ├── gold_set.jsonl                     curated gold set
│   ├── fixtures/                          recorded source responses
│   └── results/                           reports, metrics and calibration artifact
└── frontend/                              Vite + React + TS + Tailwind
```

Each source is independent: a failure in one never prevents the others from being searched. Queries, attempts, candidate records, URLs, timestamps, raw excerpts and metadata differences are stored per reference.

The UI, API, reports and evaluation all read from the same source registry. Adding a source does not require hard-coded UI changes.

## Source registry

Sources are defined in `backend/app/adapters/registry.py` with:

- key and display label;
- description;
- adapter type;
- supported query capabilities;
- key requirement;
- default-selection flag;
- configured status.

`GET /api/sources` exposes this metadata to the frontend.

Default-selected sources: WSC, Google Scholar, Crossref, OpenAlex and DataCite. Semantic Scholar is registered but not selected by default because it is rate-limited without an API key.

### Source-specific capabilities

Query strategies are planned per source:

| Source | Capabilities |
| --- | --- |
| WSC | exact title, normalized title, partial title, author+year, author, journal+year |
| Google Scholar | exact title, title+author, author+year, DOI, citation fallback |
| Crossref | DOI, exact title, title+author, author+year, journal+year |
| OpenAlex | DOI, exact title, title+author, author+year, journal+year |
| DataCite | DOI, exact title, title+author, title |
| Semantic Scholar | DOI, exact title, title+author, author+year |

## Source notes

### WSC

- The WSC REST API is taxonomy-only and does not search the bibliography.
- The bibliography uses a server-rendered `GET /bibliography/search` form with fields such as `bAuthors`, `bTitle`, `bYear` and `bPublisher`.
- The client uses conservative GET requests with configurable delay and retry.
- Playwright rendering is available as an opt-in fallback with `WSC_USE_PLAYWRIGHT=true`.
- Absence in WSC means "not in this catalog", not "invalid publication".

### Google Scholar

- No permitted public API is available.
- Default mode is `SCHOLAR_PROVIDER=none`; the client performs no automated Scholar request and reports `SEARCH ERROR` with an actionable message.
- Authorized provider adapters are included for SerpAPI and Serper.
- Direct browser access is strictly opt-in: `SCHOLAR_PROVIDER=direct` **and** `SCHOLAR_ALLOW_DIRECT_BROWSER=true`.
- The client stops on CAPTCHA/unusual-traffic signals and does not attempt to evade them.

### Crossref and OpenAlex

- No key is required.
- `CROSSREF_MAILTO` and `OPENALEX_MAILTO` are optional polite-pool identifiers.
- Both support DOI and bibliographic metadata queries.

### DataCite

- No key is required.
- Useful for datasets, reports and DOI-registered research objects.
- Configured with `DATACITE_BASE_URL`.

### Semantic Scholar

- Works without a key but is rate-limited.
- `SEMANTIC_SCHOLAR_API_KEY` raises limits where available.
- Configured with `SEMANTIC_SCHOLAR_BASE_URL`.

## Run locally

Backend (Python 3.11+):

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # optional; configure Scholar if needed
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to `http://127.0.0.1:8000`.

Useful health checks:

```bash
curl http://127.0.0.1:8000/api/health
curl http://127.0.0.1:8000/api/sources
```

## Environments and deterministic replay

`APP_ENV` controls schema initialization:

- `local` and `test`: create tables automatically;
- `staging` and `prod`: require Alembic migrations.

`SOURCE_MODE` selects adapter behavior:

- `live`: real network adapters;
- `replay`: recorded fixtures, no network;
- `fake`: deterministic test adapter.

Per-source overrides are `WSC_ADAPTER` and `SCHOLAR_ADAPTER`.

```bash
# Staging/prod schema
cd backend
alembic upgrade head

# Run with recorded responses
APP_ENV=test SOURCE_MODE=replay uvicorn app.main:app --reload --port 8000
```

Replay fixtures live in `evaluation/fixtures/{source}/` and are addressed by a SHA-256 hash of the request URL or provider query.

The current fixture recorder supports WSC and Scholar:

```bash
cd backend
.venv/bin/python -m evaluation.record_gold_fixtures --limit 1
.venv/bin/python -m evaluation.record_gold_fixtures --ids ref-001,ref-011
```

## Gold-set annotation

The gold set is `evaluation/gold_set.jsonl`. Parsed fields are curated for 25 references. Source labels are incomplete and must be filled manually from evidence; the system deliberately does not fabricate them.

To prepare a review worksheet:

```bash
cd backend
.venv/bin/python -m evaluation.prepare_annotation
```

This writes `evaluation/annotation/candidates.jsonl` with:

- original citation;
- parsed fields;
- current labels;
- per-source attempts;
- candidate records and URLs;
- blank annotation fields for review.

A human annotator fills `expected_<source>_status`, `accepted_candidate_urls_by_source`, `expected_combined_status`, `annotator`, `annotated_at` and notes. Then merge only the explicit values:

```bash
cd backend
.venv/bin/python -m evaluation.prepare_annotation \
  --apply-labels evaluation/annotation/candidates.jsonl \
  --output-gold-set ../evaluation/gold_set.jsonl
```

Invalid statuses are rejected. Unfilled fields are never inferred.

## Evaluation workflow

Run deterministic replay evaluation:

```bash
cd backend
.venv/bin/python -m evaluation.run_evaluation
```

Outputs:

```text
evaluation/results/report.md
evaluation/results/results.json
evaluation/results/results.csv
evaluation/results/calibration.json
```

The report includes:

- parser field accuracy;
- label coverage per source;
- per-source status precision/recall/F1;
- found/not-found binary metrics;
- combined-status accuracy;
- rank@1 and rank@3 for accepted candidate URLs;
- confidence-calibration status;
- parser errors;
- explicit limitations derived from actual coverage.

The runner uses `SOURCE_MODE=replay` and `APPLY_CALIBRATION=false` so calibration is fitted from raw heuristic scores. It makes no network requests.

## Confidence calibration

Heuristic similarity scores are not probabilities. The system supports Platt calibration:

```text
calibrated = sigmoid(a * logit(raw_confidence) + b)
```

- Runtime applies calibration when `APPLY_CALIBRATION=true` and a trained artifact exists.
- Evaluation fits `a` and `b` from labelled source decisions.
- Fitting requires at least 10 labelled score pairs with both positive and negative examples.
- Otherwise the artifact stays `insufficient_labels` and runtime uses the identity mapping.

Configuration:

```bash
APPLY_CALIBRATION=true
CALIBRATION_PATH=/absolute/path/to/evaluation/results/calibration.json
```

`evaluate_candidate()` retains both `raw_confidence` and calibrated `confidence`.

## Reference parsing

The parser is style-agnostic. It can extract fields from:

- numbered and author-year citations;
- GB/T 7714;
- APA, MLA, Chicago, Vancouver and IEEE;
- BibTeX entries;
- RIS records;
- arXiv-style preprints;
- DOI-first and plain unstructured citations.

It uses DOI/identifier extraction, quoted titles, structural markers such as `vol.`, `no.` and `pp.`, publisher/year cues, and structured-format parsers. Unknown or ambiguous fields remain empty and are listed in `parse_notes`; the parser does not invent data.

## User workflow

The UI uses a calm “Evidence Light” theme: slate canvas, white surfaces, one indigo action color, semantic status colors, monospace evidence text, clear selected-row accents, visible focus rings and undoable review decisions.

1. Paste bibliography text or upload `TXT`, `DOCX`, `PDF`, `XLSX` or `CSV`.
2. Review parsed fields. Missing fields are flagged; nothing is invented.
3. Inspect duplicate warnings. Duplicates are skipped before storage.
4. Select any registered sources and start verification.
5. Monitor per-reference progress and per-source status. Cancel is available during a run.
6. Inspect candidate records, field-level evidence, search attempts and review history.
7. Accept/reject/uncertain decisions are persisted with reviewer, note, source, candidate and timestamp.
8. Export reports as JSON, CSV or XLSX.

Keyboard shortcuts in triage:

- `j` / `k`: move between references;
- `a`: accept the best available candidate;
- `r`: reject the reference;
- `?`: toggle shortcut help.

## Verification semantics

Per-source statuses:

- `FOUND`
- `POSSIBLE MATCH`
- `MANUAL REVIEW`
- `NOT FOUND`
- `SEARCH ERROR`

Combined statuses are computed over the selected sources of the latest run. Examples:

- `VERIFIED IN ALL SELECTED SOURCES`
- `VERIFIED IN CROSSREF`
- `VERIFIED IN 3 SOURCES`
- `NOT LOCATED IN SELECTED SOURCES`
- `MANUAL REVIEW REQUIRED`
- `VERIFICATION INCOMPLETE`

Rules:

- Search errors are never negative results.
- A reference found in one source is not classified as absent from all sources.
- DOI agreement is strong evidence, but conflicting metadata still triggers review.
- Similarity thresholds generate candidates; they do not by themselves verify a publication.
- Stale matches from older runs do not affect the combined status of the latest run.
- Reports include dynamic per-source status columns and only latest-run evidence.

## Adding a new source

1. Implement an adapter with `source`, `capabilities` and `async search(reference, stop_callback=None)`.
2. Normalize results into `SourceCandidate` and `SearchAttemptResult`.
3. Add a `SourceSpec` to `backend/app/adapters/registry.py`.
4. Register live and replay classes in `get_adapter()`.
5. Add endpoint configuration in `app/config.py` and `.env.example` if needed.
6. Add parser, registry and query-planning tests.

The UI, export columns and evaluation report pick up the new source from the registry.

## API endpoints

```text
GET    /api/health
GET    /api/config/status
GET    /api/sources
POST   /api/references/preview
POST   /api/references
POST   /api/references/upload
GET    /api/references
GET    /api/references/{id}
PATCH  /api/references/{id}
DELETE /api/references/{id}
POST   /api/references/{id}/reviews
POST   /api/verification/runs
GET    /api/verification/runs
GET    /api/verification/runs/{id}
POST   /api/verification/runs/{id}/cancel
GET    /api/dashboard
GET    /api/reports
GET    /api/reports/export?format=json|csv|xlsx
```

## Tests

```bash
cd backend
.venv/bin/python -m pytest -q
```

Frontend type-check/build:

```bash
cd frontend
npm run build
```

## Frontend state model

The URL is the source of truth for navigation:

```text
#/overview
#/import?step=1
#/triage?ref=123
```

Reloading preserves the active screen and selected reference. Browser back/forward also works because navigation uses hash routing, which does not require server-side rewrites.

Server data is fetched per view from the shared API client. Review decisions are undoable through a short-lived undo state, and a top-level error boundary prevents a single component failure from blanking the whole workspace.

## Known limitations

- Gold-set source labels remain incomplete; current coverage is shown in `evaluation/results/report.md`.
- Confidence calibration is currently `insufficient_labels` until more manual labels are supplied.
- Replay fixture recording is implemented for WSC and Scholar; other adapters have replay subclasses but need fixtures recorded before large replay evaluations.
- Google Scholar access depends on an authorized provider or explicit direct-access opt-in.
- SQLite is suitable for local evaluation, not multi-user production.
- Auth, tenancy, durable workers, PostgreSQL, rate limiting and observability are not yet implemented.
