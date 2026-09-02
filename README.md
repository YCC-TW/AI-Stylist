# AI-Stylist

AI-Stylist is a master's-level software project focused on building a personal virtual wardrobe and outfit recommendation system.

## Initial project structure

- `backend/` — backend application, APIs, data models, and recommendation logic
- `frontend/` — user interface
- `docs/` — architecture notes, screenshots, and project documentation

## First development milestone

Build a minimal virtual wardrobe that can store clothing items with images and structured attributes, then display and manage those items through the application.

## Backend foundation

The backend foundation uses Python, FastAPI, synchronous SQLAlchemy, SQLite, and Alembic. It currently exposes only a database-backed health check; the wardrobe data model and CRUD API are intentionally deferred.

### Local setup

From the `backend` directory:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

The API health check is available at `GET /api/v1/health`, and interactive API documentation is available at `/docs`.

Run the backend tests with:

```powershell
pytest
```

Configuration uses environment variables prefixed with `AI_STYLIST_`. Copy `backend/.env.example` to `backend/.env` to override local defaults. Runtime SQLite files are not committed.

The current prototype is deliberately single-user and has no authentication. Database state will be authoritative when later wardrobe operations coordinate database records with local image cleanup.
