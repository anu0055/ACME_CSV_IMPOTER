# Acme CSV Importer

A FastAPI-based system that ingests very large product CSVs (500k+ rows), keeps progress visible in real time, and exposes intuitive UIs for product CRUD operations, bulk deletes, and webhook management. Imports run through Celery workers so the web tier remains responsive even on platforms with 30‑second request limits.

## Feature Highlights
- **Streaming uploads with SSE progress** – files are stored in chunks, queued to Celery, and progress is pushed via Redis + server-sent events. Users see parsing/processing/completion states plus retryable errors.
- **High-volume ingestion** – CSV rows are chunked (configurable) and upserted via PostgreSQL `ON CONFLICT`, overwriting duplicates by SKU case-insensitively. Invalid rows are counted without halting the batch.
- **Product management UI** – filter by SKU/name/description/active, paginate results, edit inline via a modal, and bulk delete everything with confirmation.
- **Webhook administration UI** – create/edit/test webhook endpoints, toggle active state, and view the last trigger time. Upload completion automatically dispatches payloads to active hooks.
- **Audit trail** – each upload is recorded in `upload_history` with row counts, durations, and failure reasons. The UI surface shows the latest 20 runs.

## Architecture
| Component | Purpose |
| --- | --- |
| FastAPI | REST API, static file hosting, dependency injection |
| Async SQLAlchemy + PostgreSQL | Persist products, upload history, and webhook configs |
| Celery + Redis | Background CSV imports and webhook fan-out |
| Redis | Celery broker/result backend and realtime progress cache |
| Static HTML/JS | Lightweight frontends for uploads, products, and webhooks |

```
Browser ⇄ FastAPI ⇄ PostgreSQL
             ⇅
           Redis  ← Celery workers (CSV import + webhooks)
```

## Getting Started
1. **Prerequisites**
   - Python 3.12+
   - PostgreSQL 14+
   - Redis 6+
   - (Optional) RabbitMQ if you prefer it over Redis for Celery

2. **Environment**
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate        # Windows
   source .venv/bin/activate       # macOS/Linux

   pip install -r requirements.txt
   cp .env.example .env            # then fill DATABASE_URL, SECRET_KEY, etc.
   ```

3. **Database setup**
   Create your PostgreSQL database (e.g., `acme_db`) and update `DATABASE_URL` in `.env`. The FastAPI app will automatically run `Base.metadata.create_all()` during startup so tables appear on first launch. For production, swap this for Alembic migrations.

4. **Run services**
   ```bash
   # API
   uvicorn app.main:app --reload

   # Celery worker (same env as the API)
   celery -A app.tasks.celery_app.celery_app worker --loglevel=info
   ```

5. **Access the UI**
   - Upload Dashboard: `http://localhost:8000/static/index.html`
   - Product Manager: `http://localhost:8000/static/products.html`
   - Webhook Manager: `http://localhost:8000/static/webhooks.html`
   - API docs: `http://localhost:8000/api/docs`

6. **Testing**
   ```bash
   pytest
   ```
   Tests use SQLite in-memory; they focus on product CRUD, filtering, and bulk delete behavior.

## Importing the Provided `products.csv`
1. Ensure the API and Celery worker are running and `.env` points to the same PostgreSQL/Redis instances.
2. Navigate to the Upload UI and choose the supplied `products.csv`. Progress will stream immediately; the history table records successes/failures.
3. After completion, visit the Product UI to filter and paginate through the imported records.

## Deployment Tips
- Use environment-specific `.env` files (or secret managers) to supply `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, and CORS origins.
- Platform timeouts (e.g., Heroku’s 30s) are handled because the upload endpoint simply stores the file and enqueues Celery work. Ensure your worker dyno/container has enough memory for chunked CSV parsing or scale out Celery workers for higher throughput.
- Configure persistent storage for the `UPLOAD_DIR` temp files (or switch to object storage) if running in read-only containers.
- Expose the `/api/health` endpoint to your load balancer for readiness checks.

## Tech Stack
- FastAPI + Uvicorn
- SQLAlchemy 2.0 (async) + PostgreSQL
- Celery 5 + Redis
- aiofiles, httpx
- Plain HTML/CSS/JS frontends (no build step)

Feel free to extend the project with authentication, multi-tenant uploads, richer CSV validation rules, or an SPA frontend if needed. Contributions and deployment notes are welcome via PRs/issues once this is pushed to GitHub.
