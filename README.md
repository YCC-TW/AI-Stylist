# AI-Stylist

AI-Stylist is a master's-level software project focused on building a personal virtual wardrobe and outfit recommendation system.

## Initial project structure

- `backend/` — backend application, APIs, data models, and recommendation logic
- `frontend/` — user interface
- `docs/` — architecture notes, screenshots, and project documentation

## First development milestone

Build a minimal virtual wardrobe that can store clothing items with images and structured attributes, then display and manage those items through the application.

## Backend foundation

The backend foundation uses Python, FastAPI, synchronous SQLAlchemy, SQLite, and Alembic. It includes a database-backed health check and the route/service structure used by the wardrobe API.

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

## Wardrobe data model

The first wardrobe schema uses controlled category, color, season, and occasion vocabularies. Seasons and occasions are normalized association records; an all-season item has all four season records rather than a special database value. Create and update schemas require at least one season and one occasion so items retain the structured context needed by later filtering and recommendation logic.

API schemas separate user-supplied wardrobe metadata from backend-generated image metadata. When a future PATCH request supplies `seasons` or `occasions`, the supplied list will replace the item's complete existing set rather than adding to it.

The first wardrobe API supports creating an item with multipart `metadata` JSON and an `image`, listing items, retrieving one item, and retrieving its image. Images are validated with Pillow and stored under `backend/data/uploads/` with UUID filenames. Accepted formats are JPEG, PNG, and WebP, up to 10 MB.
