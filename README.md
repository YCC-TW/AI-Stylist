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

API schemas separate user-supplied wardrobe metadata from backend-generated image metadata. When a PATCH request supplies `seasons` or `occasions`, the supplied list replaces the item's complete existing set rather than adding to it.

The first wardrobe API supports creating an item with multipart `metadata` JSON and an `image`, listing items, retrieving one item, and retrieving its image. Images are validated with Pillow and stored under `backend/data/uploads/` with UUID filenames. Accepted formats are JPEG, PNG, and WebP, up to 10 MB.

Basic lifecycle operations are also supported:

- `PATCH /api/v1/clothing-items/{id}` accepts partial JSON metadata and returns 200. Omitted fields remain unchanged; `{}` is a no-op. Explicit null clears `subcategory`, `secondary_color`, or `notes`; required fields cannot be null. Supplied season/occasion lists must be nonempty and unique. Meaningful changes update `updated_at`.
- `PUT /api/v1/clothing-items/{id}/image` accepts a multipart `image` and returns 200. It saves and commits the new image metadata before removing the old file. Database failure rolls back and removes the new file, preserving the old one.
- `DELETE /api/v1/clothing-items/{id}` permanently deletes the item and its associations, returning an empty 204 response. The image is removed only after the database commit.

Missing items return 404. Filesystem cleanup failures after a successful replacement or deletion are logged; the committed operation remains successful. This may leave an orphan file but preserves the authoritative database state.

## React wardrobe interface

The frontend uses React, TypeScript, Vite, ordinary React state, and plain CSS. It provides a responsive wardrobe grid, search/filter/sort controls, item details, image-and-metadata creation, metadata editing, image replacement, and confirmed permanent deletion. Profiles and recommendations are not implemented yet.

Start the backend as described above at `http://localhost:8000`. In a second terminal, from `frontend/` (Node.js 22.12+; Node 24 is used for development):

```powershell
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. `VITE_API_BASE_URL=http://localhost:8000` in `frontend/.env` controls the backend origin for both requests and images; this is also the default. Restart Vite after changing it. Vite environment values are public browser configuration, not secrets. The dev server uses a fixed port and fails if 5173 is occupied.

Backend CORS permits only `http://localhost:5173` and `http://127.0.0.1:5173`, the wardrobe HTTP methods, and the Content-Type header; credentials are not enabled. This is local-development configuration, not production deployment or authentication.

The UI has simple in-app views, not a routing library: use its Back/Cancel buttons; browser reload returns to the wardrobe. All requests live in `src/api/clothingItems.ts`. Create sends multipart `metadata` JSON and `image`; edit sends only editable metadata as JSON, including complete season/occasion sets and null for cleared optional fields. Image replacement sends only the file, and returned `updated_at` versions image URLs to prevent stale caching. Successful mutations update the detail view from API responses and refetch the current query without reloading. The backend remains the validation authority.

Validation from `frontend/`:

```powershell
npm run build
npm test
```

The build includes strict TypeScript checking. Vitest and React Testing Library cover API request/error handling and core user workflows; no separate lint framework is configured. Keep backend validation passing with `pytest -q -W error`, `alembic upgrade head`, `alembic check`, and `python -m compileall app tests` from `backend/`.

### Wardrobe search, filtering, and sorting

`GET /api/v1/clothing-items` still returns an array of items. Optional query parameters:

- `q`: trimmed, case-insensitive substring search across name, subcategory, and notes. Blank text means no search. `%` and `_` are literal characters, not wildcards. Matching uses SQLite's built-in case handling (ASCII case-insensitive, not full Unicode case folding).
- `category`, `color`, `season`, `occasion`: one value from each existing controlled vocabulary. Color matches either primary or secondary color. Season and occasion use association-existence checks without duplicate results.
- `formality_min`, `formality_max`: inclusive bounds from 1 through 5. A reversed range or invalid enum/sort value returns 422.
- `sort_by`: `name`, `created_at`, `updated_at`, or `formality_level`; `sort_order`: `asc` or `desc`. Name sorting is case-insensitive under SQLite's built-in lower function. The default is `created_at desc`, with ascending ID as the tie-breaker for every sort. The previous query had no explicit ordering; no-parameter requests still return the complete wardrobe with the same response schema.

Different filters combine with AND; searchable fields and the two color fields match with OR within their respective filters. For example, `/api/v1/clothing-items?category=top&color=white&season=summer&occasion=work` requires all four criteria.

In My Wardrobe, choose controls above the grid and click **Apply** (or press Enter in search). **Clear Filters** clears search/filter values and restores newest-first sorting immediately. Active criteria survive add/detail/edit views, but not a browser reload. All mutations refetch the active query, so an edited item can disappear from its previous category and updated-at sorting stays correct. A failed refetch is shown separately from a successful mutation. When a filtered query is empty, one unfiltered request distinguishes an actually empty wardrobe from no matching results; **Show all clothing** clears the filters. No client-side filtering rules, extra dependencies, pagination, or schema migrations were added.
