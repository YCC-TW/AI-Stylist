# AI-Stylist: professor demo guide (Task M)

**Goal:** a 6–8 minute demonstration of the existing local prototype, not a new
feature release. Reference implementation: Task L commit
`a0659d1696d85e4bd3d401e2f56a8db260523cd9`.
The presenter reports that the Task L browser checklist is complete.

Use only the existing **19-item synthetic demo wardrobe**, its one synthetic
profile, and locally generated labeled placeholder images. Never use the personal
development wardrobe. Do not create, edit, delete, reset, or reseed records for
this presentation. This guide does not authorize another paid preparation test.

## 1. Prepare before sharing the screen

- Use this checkout with its existing backend virtual environment and installed
  frontend dependencies. Python, FastAPI, synchronous SQLAlchemy, SQLite/Alembic,
  and React/TypeScript/Vite are the implemented stack. Node requires 22.12+.
- Open two new PowerShell terminals: one in `backend/`, one in `frontend/`.
  Relative paths below depend on those working directories. If activation is
  blocked, use `.\.venv\Scripts\python.exe` instead of `python` in backend
  commands; do not weaken machine-wide execution policy.
- Close private wardrobe tabs, credential editors, and unrelated browser tabs.
  Never display `.env`, a complete settings dump, request headers, or API keys.
  Do not enable SDK/HTTP debug logging. Keep the laptop powered and notifications
  silenced. Have this guide available locally, even if internet access fails.
- Before connecting the browser, check whether ports are already occupied:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8000,5173 -ErrorAction SilentlyContinue |
    Select-Object LocalAddress,LocalPort,OwningProcess
```

If anything is listening, identify it privately and stop only your known previous
development/demo server using Ctrl+C in its terminal. Do not kill an unknown
process or query an unidentified backend: it could serve personal data. Continue
when both ports are free, then start the servers below yourself. No public bind,
tunnel, cloud service, or authentication setup is needed.

### Backend: live AI demonstration

In the new terminal **inside `backend/`**:

```powershell
.venv\Scripts\Activate.ps1

$env:AI_STYLIST_DATABASE_URL = 'sqlite:///./data/demo/ai_stylist_demo.db'
$env:AI_STYLIST_UPLOAD_DIRECTORY = './data/demo/uploads'

Remove-Item Env:AI_STYLIST_OPENAI_API_KEY -ErrorAction SilentlyContinue
```

The last command removes only the current terminal's credential override; it does
not delete or edit `backend/.env`. The fresh backend will load the existing key
privately from that file. Environment settings override `.env`, and settings are
cached per backend process: an old server will not pick up these terminal changes.
Do not overwrite `.env` or change the configured `gpt-6-luna` model.

**Important:** the older [Task K offline instructions](evaluation.md) disable AI
with an explicitly empty key. Do **not** apply that empty-key override for this
live demonstration. Do not print environment-variable values while diagnosing it.

Before starting the server, run this local-only path/configuration guard in the
same terminal. It checks existing paths; it does not seed, migrate, or connect to
any database. Stop if it fails rather than starting with default settings.

```powershell
@'
from pathlib import Path
from sqlalchemy.engine import make_url
from app.core.config import BACKEND_DIR, get_settings
from scripts.seed_demo_data import validate_demo_paths, MARKER, MARKER_CONTENT

s = get_settings()
demo = BACKEND_DIR.resolve() / "data" / "demo"
database, uploads = demo / "ai_stylist_demo.db", demo / "uploads"
validate_demo_paths(database, uploads)
assert database.is_file() and uploads.is_dir(), "Existing demo is missing; stop."
assert (demo / MARKER).read_text(encoding="utf-8") == MARKER_CONTENT
url = make_url(s.database_url)
assert url.drivername == "sqlite" and Path(url.database).resolve() == database
assert s.upload_directory.resolve() == uploads
assert s.openai_model == "gpt-6-luna", "Unexpected model; stop and review privately."
print("PASS: existing isolated demo database/uploads selected; model gpt-6-luna.")
'@ | python -
if ($LASTEXITCODE -ne 0) { throw 'Demo path/configuration check failed. Do not start.' }

python scripts/check_openai.py
if ($LASTEXITCODE -ne 0) { throw 'Offline key configuration check failed. Use the fallback.' }

python -m uvicorn app.main:app --port 8000
```

The diagnostic above is **offline**: expect configured=yes, placeholder=no,
model=`gpt-6-luna`, and “Live API check: not requested.” It cannot prove current
authentication, billing, or connectivity. Do not add `--live` or `--structured`.
If demo paths/data are missing, stop and request approval for a separate recovery;
do not run `seed_demo_data.py` or its destructive `--reset` option here.

### Frontend and connection verification

In the second terminal **inside `frontend/`**:

```powershell
$env:VITE_API_BASE_URL = 'http://localhost:8000'
npm run dev
```

This process-only, nonsecret override prevents a stale frontend `.env` origin from
pointing at another backend; no configuration file is overwritten. If PowerShell
blocks `npm.ps1`, use `npm.cmd run dev`. Vite uses strict port 5173. Open
<http://localhost:5173> after both servers report successful startup.

Only after establishing that this is the server you just started:

1. Open <http://localhost:8000/api/v1/health>; expect
   `{"status":"ok","database":"ok"}`. Health alone does **not** identify the database.
2. In My Wardrobe, click **Clear Filters**: expect 19 synthetic items, including
   White Oxford Shirt, Navy Chinos, Brown Loafers, and Orange Shirt. Images should
   be labeled synthetic placeholders, not personal photographs.
3. In Preferences, confirm preferred gray/navy/white and disliked orange. Do not
   save or change anything. Common occasions and optional text are stored, but
   only preferred/disliked colors affect the current recommendation score.
4. In browser Network tools, confirm wardrobe/profile/image requests go to
   `http://localhost:8000/api/v1/...`, not another host. No OpenAI request should
   come directly from the browser. Close developer tools before presenting.
5. Rehearse the manual interview case below. Expect three ranked results and a
   saved profile applied. If counts, names, images, profile, or results differ,
   stop and investigate the demo selection without editing or resetting data.

The known server process, resolved configuration check, synthetic inventory and
profile together establish isolation; a green health check or item count alone
does not. These are read-only checks. Keep demo metadata unchanged thereafter.

## 2. Timed walkthrough and speaking script

Target **7 minutes 15 seconds**, including normal UI transitions. Rehearse once
using manual recommendations only; read the AI portion aloud without submitting.
Do not rush through all score details or every Q&A answer. If provider latency
consumes the AI slot, move to the fallback and finish within eight minutes.

| Time | Part | On-screen action |
| --- | --- | --- |
| 0:00–0:45 | A: Introduction (45s) | Start on My Wardrobe |
| 0:45–1:45 | B: Wardrobe (60s) | Open one item; search/filter; clear filters |
| 1:45–2:30 | C: Preferences (45s) | Show saved colors without saving |
| 2:30–3:40 | D: Manual recommendations (70s) | Submit interview / fall / 3–4 / 3 |
| 3:40–5:30 | E: Describe with AI (110s) | Submit once intentionally; compare results |
| 5:30–6:20 | F: Architecture (50s) | Show the diagram below |
| 6:20–7:15 | G: Evaluation and limits (55s) | Show metrics; conclude |

### A — Introduction

Say: “AI-Stylist helps someone decide what to wear using clothes they already
own. Unlike a shopping recommender, its main purpose is to make an existing
wardrobe more useful, not to suggest products to buy. This is a single-user local
prototype. I built wardrobe management, a preference profile, and two ways to
request outfits: structured criteria or a natural-language description. The
system combines explicit recommendation rules with language-model assistance.”

### B — Virtual wardrobe

Open **White Oxford Shirt** to show its image and metadata; return without editing.
Search `Oxford`, click **Apply**, then **Clear Filters**. Demonstrate Category=Top
and Color=White with Apply, then clear again. Inventory filters do not change the
recommendation request and are not persistent changes to the wardrobe.

Say: “Each item has an image and structured information: category, colors, seasons,
occasions, and a formality level. These demo images were generated locally as
labeled placeholders; the application does not recognize clothing from images.
Search and filters make the wardrobe manageable. More importantly, the same
metadata lets the recommendation engine enforce concrete conditions instead of
guessing whether a clothing item is suitable.”

### C — User preferences

Open **Preferences**; point to preferred gray, navy, white and disliked orange.

Say: “The saved color preferences personalize the ranking. A matching preferred
color adds a bonus, and a disliked color subtracts points. A dislike is a penalty,
not a ban. The profile also stores other information, but hair color, eye color,
style text and common occasions do not currently influence ranking. I want to
distinguish what the system stores from what the implemented algorithm uses.”

### D — Manual recommendations

Open **Recommendations**, scroll to **Choose criteria manually**, and set:

- Occasion: **Interview**; Season: **Fall**.
- Minimum Formality: **3 – Smart casual**; Maximum: **4 – Business formal**.
- Number of Recommendations: **3**. Click **Generate Recommendations**.

Reference results with the unchanged seeded profile:

| Rank | Clothing | Formality fit | Preferred | Disliked | Harmony | Total |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | White Oxford Shirt + Navy Chinos + Brown Loafers | 4.5 | 4 | 0 | 3 | 11.5 |
| 2 | White Oxford Shirt + Navy Chinos + Black Dress Shoes | 4.5 | 4 | 0 | 3 | 11.5 |
| 3 | Light Blue Dress Shirt + Navy Chinos + Brown Loafers | 4.5 | 2 | 0 | 3 | 9.5 |

Expect 8 eligible items and 8 complete candidate outfits before the limit of 3.
The eligible count can include outerwear/accessories that are not used in core
outfits. These results depend on unchanged demo metadata/profile and this exact
context; they are not hardcoded into the application.

Say: “This path makes no OpenAI calls. Every selected item must match interview,
fall, and the requested formality range. The engine builds complete outfits from
eligible owned items and ranks them using this visible breakdown. The first
outfit gets 4.5 for formality, 4 for its white and navy preferences, and 3 for the
simple color-harmony rule, totaling 11.5. Its disliked-color penalty is zero;
none of these three outfits contains orange. Equal totals use a fixed tie-break,
not a language-model judgment.”

Do not claim this screen demonstrates a nonzero penalty. The controlled
preference experiment includes the verified -3 penalty case; mention it in Q&A.

### E — Describe with AI

Stay on Recommendations, scroll to **Describe with AI**, and enter exactly:

> I have a software engineering interview and want to look professional but not too formal.

Select **Fall**, limit **3**. The presenter's intentional click on
**Interpret & Recommend** is the live demonstration request. Submit once, not as
a repeated connectivity test. Preparation by an agent requires separate explicit
approval before any paid submission.

While waiting, say: “The first language-model call translates my description into
an occasion and formality range. I still choose the season. The local rules then
select and rank the outfits. A second, single batched call explains only those
selected results. The model is not choosing clothes from my wardrobe.”

Show the returned interpretation, cards, explanations, and unchanged numerical
breakdowns. The prior successful live run interpreted **interview / 3–4** and
returned the three outfits above. Future interpretation and wording can vary;
compare the *actual* returned context before expecting the same ranking.

Say: “Here the text explains why the selected pieces fit the situation, while the
scores remain the deterministic engine's scores. Images and the full wardrobe
are not sent to OpenAI. The explanation call receives limited selected-item
metadata and relevant color preferences. Generated text can still be wrong, so
I checked that it describes the displayed pieces without inventing materials or
additional clothing.” Read one short sentence, not all three explanations.

If interpretation fails, use the manual results still available in the independent
section. If explanation alone fails, the AI section retains its selected outfits
and scores with a nonblocking notice. Do not retry during the presentation.

### F — Architecture

Say: “React presents the interface, and FastAPI coordinates the request. SQLite
stores the local wardrobe and profile; images are local files. Manual criteria
go straight to the deterministic engine. Natural language first goes through
interpretation, and the completed rankings can then receive AI explanations.
The language model interprets requests and explains validated results. The
deterministic recommendation engine controls which owned clothing items are
selected, how eligibility is enforced, and how outfits are ranked.”

```mermaid
flowchart TD
    UI["React: Recommendations"] --> M["Manual criteria: FastAPI"]
    UI --> N["Natural-language request: FastAPI"]
    N --> I["OpenAI call 1: interpretation"]
    I --> V["Local schema and context validation"]
    I -. "provider failure" .-> F["Sanitized 503: use manual form"]
    V -. "invalid interpretation" .-> F
    F -. "user selects criteria" .-> M
    M --> H["Task H: hard filters, candidates, scoring, ranking"]
    V --> H
    DB[("Local SQLite: demo wardrobe and profile")] -->|"local reads only"| H
    H --> R["Final ranked owned outfits and scores"]
    R -->|"manual: no OpenAI"| D["React cards and score breakdowns"]
    R -->|"AI with outfits: selected metadata only"| E["OpenAI call 2: batched explanations"]
    E --> Q["Local validation: complete unique ranks and bounded text"]
    Q -->|"valid: available"| D
    E -. "provider failure" .-> U["HTTP 200: original outfits, explanations unavailable"]
    Q -. "invalid batch" .-> U
    R --> U
    U --> D
    R -->|"AI with no outfits: not_applicable; skip call 2"| Z["React no-complete-outfit message"]
    P["Local demo image files"] -->|"FastAPI image endpoint"| D
```

The solid `R → U` edge supplies unchanged results to the failure response; it
does not trigger a failure. Only FastAPI reads SQLite and image files. Neither
OpenAI call has database tools or direct database/image access.

### G — Evaluation and conclusion

Say: “The controlled evaluation passed all ten scenarios. It checks wardrobe
ownership, hard constraints, valid outfit structures, preference sensitivity,
and repeatability. These are correctness results on a small synthetic dataset,
not proof of general fashion quality or user satisfaction. One live explanation
scenario was also reviewed for factual grounding. The current prototype is
single-user, depends on manually entered metadata, and has no visual recognition
or weather integration. Its main contribution is a testable separation between
owned-clothing selection and optional language assistance.”

## 3. Evidence to show, without overstating it

| Task K measure | Recorded result |
| --- | --- |
| Scenarios passed | 10/10 |
| Ownership validity | 121/121 |
| Hard constraints | 121/121 |
| Outfit structure | 41/41 |
| Scenario expectations | 20/20 |
| Preference sensitivity | 3/3 |
| Determinism | 10/10 |
| No-result correctness | 1/1 |

Source: [Task K methodology and dataset](evaluation.md). Denominators count
returned top-k outfit/item appearances, including repeated items; they are not
121 different garments or measurements on all possible candidates. Scenarios
A–E use no profile, so their scores can differ from the seeded demo profile.

Non-paid reproducibility command, from `backend/` with the environment active:

```powershell
python scripts/evaluate_recommender.py
```

It uses the frozen synthetic JSON and pure engine: no database, server, image
processing, network, or API key is required. Do not run seed/reset to evaluate.

[Task L evidence](explanation-evaluation.md) records one successful live scenario
on 2026-10-19: two provider calls, application HTTP 200, three grounded rank-mapped
explanations, exact manual-result equality, and unchanged demo data. It also
records the earlier authentication failure; that was not an explanation-quality
success. The four-case Task K AI interpretation specification was not executed
as a live benchmark. Do not claim an LLM accuracy percentage from these records.

The Task L publication checks passed 549 backend tests, 104 frontend tests,
production build, Python compilation, migration checks, and whitespace/security
checks. These are automated implementation checks, not user-study results.

## 4. Offline fallback and recovery

Default response to provider trouble: **do not repeatedly submit**. Say,
“The language service is unavailable, but the local recommendation engine is
independent. I can provide the same structured criteria manually.” Stay within
the timed slot and continue with manual interview / fall / 3–4 / 3.

| Situation | Safe action and honest explanation |
| --- | --- |
| Internet failure | Keep local servers running; use manual recommendations. No internet is needed for installed local assets or SQLite. |
| Authentication, rate limit, quota, or model-access failure | Do not expose the key or diagnose the account on the projector. Interpretation fails safely; use manual mode and investigate privately afterward. |
| Timeout or slow request | Do not click again. Discuss the diagram or use manual mode while waiting. Two sequential calls can each consume the configured timeout (default 30s each); this is not a guaranteed total wall-clock deadline. |
| Explanation failure only | Explain the nonblocking unavailable notice; retain and present the ranked outfits and score breakdowns. Successful interpretation is not discarded. |
| No complete outfit | This is a valid HTTP 200 empty result, not a crash. Check actual occasion/season/range; use the known manual case. Never relax filters silently or invent missing pieces. No explanation call occurs for empty AI results. |
| Backend startup / port problem | Stop troubleshooting after a short check of working directory, virtual environment, port owner and demo paths. Do not start a default personal backend or kill unknown processes. Without a working backend the UI cannot generate manual outfits; use the offline evaluator and local guide instead. |
| Frontend unavailable | With a verified demo backend, use `/docs` for **only** the manual `/api/v1/recommendations` request below. If the backend is also down, use the evaluator. |

Manual API body for Swagger at <http://localhost:8000/docs>:

```json
{"occasion":"interview","season":"fall","formality_min":3,"formality_max":4,"limit":3}
```

For a deliberately AI-disabled rehearsal, stop the backend and keep the same demo
database/upload settings. Use this portable process-only launch from `backend/`:

```powershell
python -c "import os; os.environ['AI_STYLIST_OPENAI_API_KEY']=''; import uvicorn; uvicorn.run('app.main:app', host='127.0.0.1', port=8000)"
```

This sets a genuinely empty key inside Python even on PowerShell versions where
assigning an empty environment string removes the variable. It cannot change
`.env` and leaves manual functionality available. To return to live mode, stop it
and repeat the live startup instructions in a new terminal. Usually no restart
is needed for a provider outage: simply use the manual form.

Optional backup: before presentation, keep genuine screenshots from a completed
run labeled “Historical Task L result — date, synthetic demo.” Do not invent
screenshots, mock provider success in the UI, or describe historical evidence as
today's live output. This task does not create or claim new screenshots.

## 5. Technical answers for professor questions

1. **Why use an LLM rather than rules for everything?** Natural language has many
   ways to describe the same situation. The LLM provides a convenient input and
   explanation layer; explicit rules keep selection testable and reproducible.
2. **Why not let the LLM select outfits?** Owned-item eligibility, filtering and
   ranking must remain under application control. The interpreter cannot return
   selected item IDs, and the explainer receives already selected outfits with no
   mechanism to replace them.
3. **How is the score calculated?** Let `t=(minimum+maximum)/2`. Sum
   `max(0, 2-abs(item.formality_level-t))` across items. Add +2 per item matching
   any preferred primary/secondary color, and -3 per item matching any disliked
   primary/secondary color. Either contribution applies at most once per item;
   both can apply to an item with different preferred/disliked colors. Add +1 for
   each unordered pair whose primary colors match or where either primary is
   black, white, gray, beige, brown or navy. Total all four components; sort
   descending, then separates before dresses, then ascending category-ordered
   item IDs. Totals are not normalized probabilities or normalized by outfit size.
4. **Is it AI if ranking is deterministic?** It is a hybrid AI-assisted system:
   a pretrained language model interprets/explains, while an explicit algorithm
   recommends. No custom fashion model was trained and the ranking is not learned.
5. **How do you prevent hallucinated clothing?** Returned cards are built only
   from eligible stored records. Structured Outputs constrain response fields;
   local validation checks occasion/range and explanation ranks/text bounds.
   Prompts prohibit invented attributes, but structural validity cannot guarantee
   that every sentence is true. That remaining limitation requires review.
6. **What if OpenAI is unavailable?** Interpretation failure yields sanitized 503
   and manual guidance. Explanation failure yields 200 with original outfits and
   an unavailable status. Manual recommendations do not call either AI service.
7. **How was quality evaluated?** Separate automated tests, controlled deterministic
   scenarios, one reviewed live explanation case, and the presenter's completed
   browser checklist. No broad fashion-quality study or user-satisfaction claim.
8. **What are the main limitations?** Local single-user operation, manual metadata,
   simple heuristics, limited outfit structures, and fallible network-dependent
   prose. See the next section for the exact scope.
9. **How could it improve?** Broader human evaluation and calibrated preferences;
   later wardrobe coverage/gap analysis, redundant-item detection and purchase
   evaluation. Weather and optional recognition could be researched later. These
   are proposal/future-work directions, not implemented features.
10. **What was most challenging?** A defensible engineering challenge to discuss
    is preserving deterministic recommendations while adding an unreliable
    external text service: privacy-minimized payloads, rank mapping, sanitized
    errors, and safe fallback. Personalize this answer to your actual experience;
    do not invent a development anecdote.

**Cost and privacy follow-up:** both existing services use the configured
`gpt-6-luna`, Responses API, `store=False`, and zero automatic retries. One UI
submission makes one interpretation call and at most one batched explanation
call, not one per outfit. Output caps are 2048 and 4096 tokens respectively.
There is no background API polling. Cancellation in the browser does not
guarantee cancellation or prevent billing for backend/provider work already begun.
Keep the same model; do not run paid diagnostics or stress tests during preparation.

Interpretation receives the description and controlled vocabulary/schema guidance.
Explanation receives the request/context, selected names/categories/colors/formality,
ranks/types/scores, and saved color preferences intersected with selected colors.
No images, IDs, paths, notes, unselected wardrobe, or full profile are sent.
Names/descriptions may themselves contain sensitive text: use only synthetic data.
The app saves no prompt/explanation history. `store=False` is not a claim of zero
provider retention; [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data)
still apply. [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)
help enforce a schema, not factual truth. The documented
[gpt-6-luna model](https://developers.openai.com/api/docs/models/gpt-6-luna)
supports Responses and structured outputs; availability to this account is not
re-established by an offline configuration check.

## 6. Known limitations: implemented versus proposed

- Single-user local prototype; no authentication or public production deployment.
- Quality depends on manually entered clothing metadata. No automatic clothing
  recognition, computer vision, visual analysis, or learned fashion compatibility.
- Color harmony is a fixed heuristic, not a trained model. Raw additive totals
  can favor three-piece separates over two-piece dress outfits. Candidate counts
  grow combinatorially; this is designed for a small local wardrobe, not a catalog.
- User-selected season, no automatic weather/location integration.
- No feedback learning, recommendation history, or learned style preferences.
- Core composition is top + bottom + footwear, or dress + footwear. Outerwear and
  accessories may be stored/filtered but are not added to recommended outfits.
- Explanations can make unsupported claims; the LLM's wording and interpretation
  are not guaranteed to repeat. Network access and paid API availability are required
  for AI mode, not for local manual recommendations.
- Wardrobe analytics, coverage/gap analysis, redundancy detection and purchase
  evaluation appear in the proposal but are **not completed user-facing features**.

## 7. Final checklist and shutdown

- [ ] Existing virtual environment/dependencies ready; no last-minute installation.
- [ ] Only known demo servers occupy 8000/5173; frontend origin verified.
- [ ] Demo database/upload guard passed; 19 labeled items and correct profile visible.
- [ ] No reset, reseed, migration, upload, deletion, or profile save is planned.
- [ ] `.env` stays private and unchanged; no debug logging; model still gpt-6-luna.
- [ ] Offline key check only; no paid preparation request without separate approval.
- [ ] Manual interview case rehearsed, three reference outfits/scores checked.
- [ ] Guide/diagram and evaluator available offline; historical evidence labeled.
- [ ] Browser checklist completed by presenter; zoom and screen-sharing area checked.
- [ ] Timer rehearsed for 7:15; one intentional live submission, then fallback if needed.
- [ ] Explain controlled correctness separately from fashion quality and live AI evidence.

After the demonstration, press **Ctrl+C** in the backend terminal and wait for
shutdown, then Ctrl+C in the frontend terminal (confirm termination if prompted).
Close both terminals to discard demo/database/frontend process overrides. Close
the demo browser tab. Do not run an ordinary development server from a terminal
that still contains demo settings. Do not reset data as cleanup.

### Task M validation record — 2026-10-19

- Documentation only: this guide and its README link; no application/configuration
  or dependency changes. No seed/reset, migration, commit or push was performed.
- All six PowerShell blocks passed syntax parsing. The exact documented Python
  path guard executed successfully; documented local links and required paths
  exist. The model is unchanged and the effective credential privately matches
  backend `.env`. No credential appears in the edited documentation.
- In-process API checks used SQLite read-only mode and `PRAGMA query_only=ON`.
  All 19 items and the single profile matched the synthetic fixture; all 19 image
  responses matched the locally generated placeholder bytes. Health and Oxford
  search passed. Manual interview results matched all three documented outfits,
  every score component, and the 8 eligible / 8 candidate counts.
- With the API key empty and both provider constructors explicitly blocked,
  AI interpretation returned the expected sanitized 503 and manual results stayed
  unchanged. Provider client constructions: zero. Paid requests: zero.
- Focused mocked explanation-fallback and OpenAI-diagnostic tests: **81 passed**
  with warnings treated as errors. The offline Task K evaluation again passed
  all 10 scenarios with every metric shown above unchanged.
- Demo database, profile, images, file hashes and creation/modification timestamps
  were unchanged. Personal wardrobe data were not accessed. Mermaid edges were
  reviewed against the endpoint branches; no new renderer dependency was added.
- No new browser session, live provider test, or timed spoken rehearsal was run
  by the agent. Browser-checklist completion is the presenter's report. The guide
  still calls for a final timing/connection check before the actual presentation;
  current network/provider availability cannot be guaranteed by offline checks.
