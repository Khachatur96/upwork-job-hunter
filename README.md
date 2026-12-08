# Upwork Job Hunter

An agentic workflow that finds Upwork jobs worth applying to:

```
fetch -> dedupe (Postgres) -> hard filters (code) -> retrieve your experience (ChromaDB RAG)
      -> score fit (Claude) -> draft proposal (Claude) -> save -> notify (Telegram)
```

Only the scoring and drafting steps use the LLM. Everything else is plain code, so it stays cheap.

## Setup

```bash
uv sync
cp .env.example .env          # then edit it
ant auth login                # or set ANTHROPIC_API_KEY in .env
```

Edit `profile/cv.md` and `profile/projects.md` with your real experience, then index it:

```bash
uv run jobhunter index-profile
```

## Run

```bash
uv run jobhunter scan         # one scan with the sample jobs in data/sample_jobs.json
uv run jobhunter serve        # API at http://localhost:8000/docs
```

API:
- `GET /jobs?status=notified&min_score=7`: list tracked jobs
- `POST /scan`: run a scan now
- `POST /jobs/manual`: paste a job you found yourself
- `PATCH /jobs/{id}` with `{"status": "applied" | "won" | "lost" | "skipped"}`

## Job source

`JOB_SOURCE=fixture` reads `data/sample_jobs.json`. Real jobs need the official Upwork API
(`JOB_SOURCE=upwork`): apply for a key at https://www.upwork.com/developer and fill in
`src/jobhunter/sources/upwork_api.py`. Scraping Upwork breaks its Terms of Service.

## Tests

```bash
uv run pytest
```

Tests use a fake LLM and an offline embedding, so they make no API calls.

## Next steps

- Wire the Upwork API source
- Schedule `jobhunter scan` (cron locally; AWS Lambda + EventBridge for 24/7)
- Docker + docker-compose with Postgres
- Feed won proposals back into `profile/` so drafts learn from what works
