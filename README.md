# Dual-Source Scientific Reference Verification System

FastAPI + React application that parses scientific references, verifies them independently against the World Spider Catalog (WSC) bibliography and Google Scholar, compares bibliographic metadata, and produces an evidence-preserving verification report.

## Architecture

```
reference-checker/
├── backend/
│   ├── app/
│   │   ├── api/routes.py                  REST API
│   │   ├── config.py                      env-driven settings
│   │   ├── database.py / models.py        SQLite + SQLAlchemy
│   │   ├── services/
│   │   │   ├── reference_parser.py        splitting, field extraction, confidence (Western + GB/T 7714)
│   │   │   ├── file_import.py             TXT/DOCX/PDF/XLSX/CSV
│   │   │   ├── wsc_client.py              WSC bibliography search
│   │   │   ├── google_scholar_client.py   authorized Scholar access
│   │   │   ├── matching_engine.py         fuzzy matching + evidence
│   │   │   ├── verification_service.py    orchestration, progress, cancellation
│   │   │   └── report_service.py          JSON/CSV/XLSX exports
│   │   └── main.py
│   └── tests/
└── frontend/                              Vite + React + TS + Tailwind
```

Each source client is independent: a failure in one never prevents the other from being searched. Search attempts, candidate records, timestamps, queries, source URLs and metadata differences are stored per reference.

## Source investigation findings

### WSC

- The WSC REST API is taxonomy-only and requires a WSCA membership API key (`https://wsc.nmbe.ch/dataresources`). It does **not** search the bibliography.
- The bibliography uses a server-rendered `GET https://wsc.nmbe.ch/bibliography/search` form with fields `bAuthors`, `bTitle`, `bTaxonIncluded`, `bYear`, `bPublisher`.
- Fields support `+` for multiple authors, `*` as wildcard, quotes for exact phrases, and year ranges such as `2010-2014`.
- Results are `<p>` blocks containing `<strong>` (year), `<i>` (journal), `<b>` (volume), DOI links and `refincluded/{id}` record links. Empty searches render `No results`.
- `robots.txt` permits all paths. The client uses conservative GET requests with configurable delay and retry; Playwright rendering is available as an opt-in fallback (`WSC_USE_PLAYWRIGHT=true`).

### Google Scholar

- No permitted public API is available. Direct scraping is rate-limited and commonly blocked by CAPTCHA/bot checks.
- Default mode is `SCHOLAR_PROVIDER=none`. The client performs no automated Scholar request and reports `SEARCH ERROR` with an actionable message.
- Authorized provider adapters are included for SerpAPI (`engine=google_scholar`) and Serper Scholar.
- Direct browser access is strictly opt-in (`SCHOLAR_PROVIDER=direct` **and** `SCHOLAR_ALLOW_DIRECT_BROWSER=true`). It stops immediately on CAPTCHA/unusual-traffic signals and never attempts to evade them.
- A Scholar result URL is always retained for manual inspection when results are available.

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

If Playwright mode is enabled, install the browser binary with `playwright install chromium`.

## Workflow

1. Paste bibliography text or upload `TXT`, `DOCX`, `PDF`, `XLSX` or `CSV`. TXT and pasted text are the primary supported formats.
2. Review parsed fields. References with missing fields are flagged `needs_review`; nothing is invented.
3. Select WSC, Google Scholar or both (default: both), then start verification.
4. Monitor per-reference progress and per-source status. Cancel is available during a run.
5. Inspect candidates, search attempts, similarity scores, differences, source URLs and retrieval timestamps.
6. Export reports as JSON, CSV or XLSX.

## Verification semantics

- Per-source statuses: `FOUND`, `POSSIBLE MATCH`, `NOT FOUND`, `MANUAL REVIEW`, `SEARCH ERROR`.
- Combined statuses follow the project matrix, including `VERIFIED IN BOTH`, `VERIFIED IN WSC`, `VERIFIED IN GOOGLE SCHOLAR`, `VERIFIED IN GOOGLE SCHOLAR; WSC REVIEW`, `VERIFIED IN WSC; SCHOLAR ERROR`, `NOT LOCATED IN EITHER SOURCE`, `MANUAL REVIEW REQUIRED` and `VERIFICATION INCOMPLETE`.
- Search errors are never treated as negative results. A reference found in one source is never classified as absent from both.
- DOI agreement is strong evidence but conflicting authors/metadata still trigger manual review. Similarity thresholds only generate candidates; they do not by themselves verify a publication.
- WSC absence means "not included in the catalog", not "publication does not exist".

## Tests

```bash
cd backend
.venv/bin/python -m pytest -q
```

Frontend type-check/build:

```bash
cd frontend && npm run build
```

## Notes

- The SQLite database is created at `data/reference_checker.db` in the project root by default and can be changed with `DATABASE_PATH`.
- The initial dataset is supplied by the user; no citations are bundled or fabricated.
- For production-scale batches, configure request delay, retry and cache TTL to match the acceptable load and the terms of each source.
