# TC Fest Face Search POC

POC service for searching people in the TC Fest photo report.

## Installation

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e .
```

## Configuration

Copy `.env.example` to `.env` and adjust settings if needed.

Similarity threshold (`SIMILARITY_THRESHOLD`) uses cosine similarity:
- default: `0.74`
- valid range: `0.0` to `1.0`
- used for both clustering and search matching

## First full indexing run

Run the full pipeline on `tcf/**`:

```bash
python -m app.cli.init_db
python -m app.cli.index_tcf --input ./tcf
python -m app.cli.cluster_persons
python -m app.cli.recalculate_attributes
```

## Run web UI

```bash
uvicorn app.main:app --reload
```

Open:
- `http://127.0.0.1:8000/`
- `http://127.0.0.1:8000/search`
- health check: `http://127.0.0.1:8000/health`

## Re-indexing flow

Regular re-run:

```bash
python -m app.cli.index_tcf --input ./tcf
python -m app.cli.cluster_persons
python -m app.cli.recalculate_attributes
```

Forced full reprocess:

```bash
python -m app.cli.index_tcf --input ./tcf --force
python -m app.cli.cluster_persons
python -m app.cli.recalculate_attributes
```

## Where artifacts are stored

- SQLite metadata DB: `data/app.db`
- Face crops: `artifacts/crops/`
- Person previews: `artifacts/previews/`
- Materialized person folders: `artifacts/persons/Person_N/`
- Reports and smoke downloads: `artifacts/reports/`
- Query uploads: `uploads/query/`

## Latest full-run summary

See `artifacts/run-summary.md` for the latest pipeline counters and acceptance smoke evidence.
