# AI-Stylist

AI-Stylist is a master's-level software project focused on building a personal virtual wardrobe and outfit recommendation system.

## Initial project structure

- `backend/` — backend application, APIs, data models, and recommendation logic
- `frontend/` — user interface
- `docs/` — architecture notes, screenshots, and project documentation

## First development milestone

Build a minimal virtual wardrobe that can store clothing items with images and structured attributes, then display and manage those items through the application.

## Evaluation and isolated demo (Task K)

From `backend/` with the Python environment activated:

```powershell
python scripts/evaluate_recommender.py
python scripts/seed_demo_data.py --reset
```

The offline evaluator measures the unchanged Task H engine using 19 synthetic
items and ten controlled scenarios, without a server, database, or OpenAI call.
The seeder targets only `backend/data/demo/`, never the development wardrobe.
Stop the demo server before `--reset`; this flag explicitly replaces demo data.
See [evaluation methodology, measured baseline, and demo launch instructions](docs/evaluation.md).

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

## Single-user preference profile

Run `alembic upgrade head` from `backend/` after updating an existing checkout. Migration `b28413d91c72` adds `user_profiles` and the normalized `user_profile_preferred_colors`, `user_profile_disliked_colors`, and `user_profile_common_occasions` tables without changing wardrobe data. A database constraint permits only internal profile ID 1; association composite keys prevent duplicates and foreign keys cascade on profile deletion. There are no accounts, authentication, sessions, or user IDs in frontend URLs.

- `GET /api/v1/profile`: 200 with the saved profile, or 404 if none exists (GET never creates one).
- `PUT /api/v1/profile`: JSON upsert, returning 200 on creation or replacement. Editable fields are `preferred_colors`, `disliked_colors`, `common_occasions`, `hair_color`, `eye_color`, `style_preferences`, and `design_preferences`. Responses add UTC `created_at` and `updated_at`, not the internal ID.
- PUT replaces the complete profile. Omitted arrays reset to `[]`; omitted text resets to `null`. Empty arrays and null text are allowed; null arrays are not. Text is trimmed and blanks become null. Hair/eye colors are free text up to 100 characters, not clothing-color enums. Style/design preferences remain uninterpreted optional text.
- Color/occasion lists reuse wardrobe vocabularies. Duplicate values, invalid values, unknown fields, and colors present in both preferred and disliked sets return 422. Lists are returned in canonical alphabetical order. Meaningful scalar or association changes advance `updated_at`; repeated equivalent saves do not.

Choose **Preferences** beside **My Wardrobe**, select colors/occasions, fill any optional text, and click **Save Preferences**. A missing profile shows a friendly empty form. Color conflicts are flagged before save and also rejected independently by the backend. Saving disables the form/navigation until completion; failures preserve input for retry. Returning to Preferences reloads saved values. Unsaved preference edits are discarded when leaving; wardrobe filters, details, and drafts remain intact. The Preferences screen stores these values; it does not request recommendations or interpret text.

## Deterministic outfit recommendations (Task H)

`POST /api/v1/recommendations` computes ranked outfits from the current wardrobe. Use Swagger at `/docs` or send JSON:

```json
{"occasion": "interview", "season": "fall", "formality_min": 3, "formality_max": 4, "limit": 3}
```

Occasion and season use the existing enums and are required, as are both formality bounds. Bounds must be JSON integers from 1–5 with minimum <= maximum; limit is an integer from 1–10 (default 3). Booleans, numeric strings, floats, unknown fields, and invalid values return 422.

- **Hard filters:** each item must contain the requested season AND occasion, and fall inside the inclusive formality range. Existing SQL wardrobe filters are reused. Missing pieces never cause these filters to be relaxed.
- **Core outfits:** exactly top + bottom + footwear (`separates`), or dress + footwear (`dress`). No outerwear/accessories, repeated records, invented items, or shopping suggestions.
- **Profile:** only saved preferred/disliked colors affect scoring. Either primary or secondary color can match, at most once per item per bonus/penalty. Missing profiles are allowed; all other profile fields (including common occasions and free text) have no effect.

For target formality `t = (formality_min + formality_max) / 2`, each candidate receives:

| Component | Exact calculation |
| --- | --- |
| `formality_fit` | Sum of `max(0, 2 - abs(item.formality_level - t))` over its items |
| `preferred_colors` | +2 per item matching any preferred primary/secondary color |
| `disliked_colors` | -3 per item matching any disliked primary/secondary color |
| `color_harmony` | +1 per unordered item pair when primary colors match OR either is black, white, gray, beige, brown, or navy; otherwise 0 |
| `total` / `score` | Sum of the four components above |

An item may earn both a bonus and penalty for different colors. Disliked colors are not exclusions; negative-scoring outfits can still be returned. Harmony uses primary colors only, with three pairs for separates and one for dresses. These are raw additive scores, not normalized by outfit size, so the specified formula can favor three-item outfits.

Rank by score descending, then separates before dress on ties, then ascending category-ordered ID tuples: `(top_id, bottom_id, footwear_id)` or `(dress_id, footwear_id)`. All candidates are evaluated, retaining only the top limit in memory; there is no hidden cutoff. Candidate evaluation grows with `tops * bottoms * footwear + dresses * footwear`, appropriate for this local prototype rather than large catalogs.

The response contains `recommendations`, `eligible_item_count`, `candidate_count`, and `profile_applied`. Each recommendation has `outfit_type`, full `ClothingItemRead` items (including image URLs), `score`, and `score_breakdown` with all four components plus `total`. Eligible count includes all items passing hard filters, even non-core categories; candidate count is the number of complete core combinations before limiting. Profile applied means a saved profile exists, even if its color lists are empty.

No complete outfit returns **200** with `recommendations: []` and the appropriate counts—not 404. Generation is read-only: no records, timestamps, associations, or image files change, and no profile is created. Task H adds no database migration or recommendation history. Task H itself never calls an LLM; its numeric breakdown supplies the outfit explanation. Task J adds optional interpretation before this unchanged engine.

## React wardrobe interface

The frontend uses React, TypeScript, Vite, ordinary React state, and plain CSS. It provides a responsive wardrobe grid, search/filter/sort controls, item details, image-and-metadata creation, metadata editing, image replacement, confirmed permanent deletion, persistent Preferences, and a Recommendations screen.

Start the backend as described above at `http://localhost:8000`. In a second terminal, from `frontend/` (Node.js 22.12+; Node 24 is used for development):

```powershell
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`. `VITE_API_BASE_URL=http://localhost:8000` in `frontend/.env` controls the backend origin for both requests and images; this is also the default. Restart Vite after changing it. Vite environment values are public browser configuration, not secrets. The dev server uses a fixed port and fails if 5173 is occupied.

Backend CORS permits only `http://localhost:5173` and `http://127.0.0.1:5173`, the wardrobe HTTP methods, and the Content-Type header; credentials are not enabled. This is local-development configuration, not production deployment or authentication.

The UI has simple in-app views, not a routing library: use its navigation and Back/Cancel buttons; browser reload returns to the wardrobe. Requests live in `src/api/`, with a shared HTTP/error helper. Create sends multipart `metadata` JSON and `image`; edit sends only editable metadata as JSON, including complete season/occasion sets and null for cleared optional fields. Image replacement sends only the file, and returned `updated_at` versions image URLs to prevent stale caching. Successful mutations update the detail view from API responses and refetch the current query without reloading. The backend remains the validation authority.

Validation from `frontend/`:

```powershell
npm run build
npm test
```

The build includes strict TypeScript checking. Vitest and React Testing Library cover API request/error handling and core user workflows; no separate lint framework is configured. Keep backend validation passing with `pytest -q -W error`, `alembic upgrade head`, `alembic check`, and `python -m compileall app tests` from `backend/`.

### Recommendations interface (Task I)

Choose **Recommendations** beside **My Wardrobe** and **Preferences**. Select an occasion and season, minimum/maximum formality (1–5, using the existing labels), and a recommendation count (1–10, default 3), then click **Generate Recommendations**. The form starts with the full 1–5 formality range and requires explicit occasion/season choices. Missing context, reversed bounds, and invalid counts are reported before submission. Inputs and Generate are disabled while a request is pending; backend validation and connection errors remain visible for retry.

Each action sends a fresh `POST /api/v1/recommendations`. Ranked cards preserve backend order and show separates (top, bottom, footwear) or dress (dress, footwear), clothing images/names/categories/primary colors/formality, and the returned score. The breakdown displays formality fit, preferred colors, disliked colors, color harmony, and total without recalculating anything in React. Images reuse the wardrobe's versioned URLs and unavailable-image fallback. Cards adapt to a single column on small screens.

A small request summary shows the submitted context, eligible-item/candidate counts, and whether a saved profile was available. Missing profiles are informational, not errors. Empty results show “No complete outfit matches the selected occasion, season, and formality” with a suggestion to adjust context; the UI never relaxes filters or generates substitute outfits.

Changing inputs clears displayed results. Leaving Recommendations clears its inputs/results and cancels or ignores pending responses, so returning after wardrobe/profile changes requires a fresh generation. Nothing is persisted across browser sessions. Existing wardrobe filters/details/drafts and the Preferences save/reload behavior are unchanged. Task I changes only the frontend and documentation, with no new dependency or migration.

### Natural-language interpretation (Task J)

Recommendations now has two independent sections: **Describe with AI** and **Choose criteria manually**. In the AI section, describe the occasion/tone in up to 1000 characters, explicitly choose a season, select 1–10 results (default 3), and click **Interpret & Recommend**. No weather or location is detected. The interpretation (occasion, formality range, and a short summary) appears above the same ranked wardrobe cards and deterministic score breakdown used by manual mode. An interpretation can succeed with zero complete outfits; it remains visible with the no-result message, without relaxing filters.

`POST /api/v1/ai/recommendations` accepts:

```json
{"prompt": "I have a software engineering interview. Professional but not too formal.", "season": "fall", "limit": 3}
```

The prompt is trimmed and must contain 1–1000 characters. Season is required; limit uses strict integer semantics. Unknown fields are rejected. The response contains `interpretation` (occasion, formality_min, formality_max, summary), `context` (the existing RecommendationRequest), and `result` (the existing RecommendationResponse). The official OpenAI Python SDK uses Responses `responses.parse(text_format=AIRequestInterpretation)` with Structured Outputs, followed by Pydantic validation, including ordered integer bounds from 1–5 and a nonblank summary of at most 300 characters.

Only the request text, allowed occasion values/mapping instructions, formality definitions, and output schema are supplied as model context. Season/count stay local. **No stored wardrobe items, names, IDs, photos, paths, or profile fields are sent to OpenAI.** Avoid typing sensitive information into the description itself. OpenAI cannot select clothes or change eligibility, scoring, ranking, or local color preferences: the validated interpretation plus the user's season/count goes to the existing Task H service. No second AI call explains outfits.

#### Optional backend configuration

From `backend/`, install the updated dependencies with `python -m pip install -e ".[dev]"`. SDK range: `openai>=3.28,<4` (validated with 3.28.0). Copy `.env.example` to `.env` only if you do not already have one; otherwise add these settings to the existing file without overwriting it:

- `AI_STYLIST_OPENAI_API_KEY`: your private API key, set only in the ignored backend `.env` or backend process environment. Leave empty to disable AI. Never put it in React, a `VITE_*` setting, screenshots, or Git.
- `AI_STYLIST_OPENAI_MODEL`: defaults to `gpt-6-luna`; override with a model available to your API project that supports Responses Structured Outputs.
- `AI_STYLIST_OPENAI_TIMEOUT_SECONDS`: defaults to 30, allowed range 1–60 seconds. The client has automatic retries disabled and a 2048 output-token cap.

Restart the backend after changing configuration. The client is created lazily per AI request and closed afterwards. No key is required to start the application or use wardrobe, Preferences, health, or manual recommendations. Missing credentials, provider/network/timeout failures, refusals, incomplete responses, and invalid interpretation output produce a sanitized 503 with manual-form guidance; invalid user input returns 422. Provider errors, credentials, and request text are not included in application error logs. Do not enable verbose SDK/HTTP logging with private requests.

Each AI action is fresh and stateless with Responses `store=False`; the application saves no prompts, interpretations, history, or usage records. This is not a guarantee of zero provider retention; OpenAI's applicable data controls still apply. AI/manual inputs and results remain separate, and manual mode stays usable during an AI request or failure. Changing AI inputs clears its stale output; leaving Recommendations aborts the browser request and ignores late responses. Browser cancellation may not stop work already underway on the backend/provider.

Tests fake the SDK boundary (including real SDK parsing over a mock HTTP transport); normal pytest explicitly blocks unmocked OpenAI client construction. Live paid smoke testing is separate and optional when a local key is configured. No database model or migration changes are needed.

### Wardrobe search, filtering, and sorting

`GET /api/v1/clothing-items` still returns an array of items. Optional query parameters:

- `q`: trimmed, case-insensitive substring search across name, subcategory, and notes. Blank text means no search. `%` and `_` are literal characters, not wildcards. Matching uses SQLite's built-in case handling (ASCII case-insensitive, not full Unicode case folding).
- `category`, `color`, `season`, `occasion`: one value from each existing controlled vocabulary. Color matches either primary or secondary color. Season and occasion use association-existence checks without duplicate results.
- `formality_min`, `formality_max`: inclusive bounds from 1 through 5. A reversed range or invalid enum/sort value returns 422.
- `sort_by`: `name`, `created_at`, `updated_at`, or `formality_level`; `sort_order`: `asc` or `desc`. Name sorting is case-insensitive under SQLite's built-in lower function. The default is `created_at desc`, with ascending ID as the tie-breaker for every sort. The previous query had no explicit ordering; no-parameter requests still return the complete wardrobe with the same response schema.

Different filters combine with AND; searchable fields and the two color fields match with OR within their respective filters. For example, `/api/v1/clothing-items?category=top&color=white&season=summer&occasion=work` requires all four criteria.

In My Wardrobe, choose controls above the grid and click **Apply** (or press Enter in search). **Clear Filters** clears search/filter values and restores newest-first sorting immediately. Active criteria survive add/detail/edit views, but not a browser reload. All mutations refetch the active query, so an edited item can disappear from its previous category and updated-at sorting stays correct. A failed refetch is shown separately from a successful mutation. When a filtered query is empty, one unfiltered request distinguishes an actually empty wardrobe from no matching results; **Show all clothing** clears the filters. No client-side filtering rules, extra dependencies, pagination, or schema migrations were added.
