# Task K: controlled evaluation and reproducible demo

## Scope and evidence

The evaluator measures the unchanged Task H filters, candidate construction,
scoring, ranking, and tie-breaking. Task J interpretation is unchanged too.
There are no new application endpoints, UI changes, dependencies, models, or migrations.

Unit/integration tests verify implementation behavior and the evaluation tools.
The separate controlled experiment uses a declared synthetic wardrobe and
hand-authored expectations. Passing provides evidence for ownership compliance,
context constraints, complete structures, preference sensitivity, and
repeatability on these inputs. It does **not** prove general fashion quality,
user satisfaction, or accuracy on unseen natural language.

## Controlled dataset and scenarios

`backend/evaluation/recommendation_cases.json` version 1.0 has 19 synthetic items:
seven tops, four bottoms, one dress, four footwear items, two outerwear items,
and one accessory. No development wardrobe data were copied.
Stable slugs make results readable; explicit numeric IDs test Task H tie-breaking.

Shared `item_defaults` plus each row supply the complete `ClothingItemRead`
input. Fixed timestamps and placeholder image metadata are evaluation-only;
the pure engine never opens images. Demo seeding records actual image sizes,
generated filenames, and creation timestamps using the same clothing metadata.
The loader validates current schemas, unique IDs/slugs, scenario references,
and metadata overrides. No YAML or CLI dependency is added.

| ID | Scenario | Context | Expected properties |
| --- | --- | --- | --- |
| A | Interview | fall, interview, 3–4 | Nonempty; Oxford available; sneakers excluded |
| B | Casual / school | fall, school, 1–3 | Casual top available; formal-only trousers excluded |
| C | Dinner / date | spring, dinner, 2–4 | Smart-casual sweater combination available |
| D | Exercise | summer, exercise, 1–2 | Exactly athletic top + shorts + running shoes; one candidate |
| E | Formal event | winter, formal_event, 4–5 | Formal dress available; casual sneakers excluded |
| F | No complete outfit | fall, interview, 3–4 | Two eligible pieces, ineligible running shoes; empty output |
| G | Preferred-color influence | fall, interview, 3–4 | White/navy preferences reverse tied alternatives; +4 bonus |
| H | Disliked-color influence | fall, dinner, 2–4 | Orange penalty reverses tie; exactly -3 points |
| I | Secondary-color preference | fall, dinner, 2–4 | Navy only in secondary color; exactly +2 and ranking reversal |
| J | Deterministic tie | fall, casual, 1–5 | Three zero-score outfits; separates first, then ordered IDs |

A–E use the full wardrobe without a profile. F–J use declared subsets. G–I
compare identical inputs with/without a profile: the lower-ID alternative wins
the baseline tie, then the preference changes that order. Other components
remain constant. J explicitly overrides five items' colors, formality, season,
and occasion to isolate both outfit-type and ID tie-breaks. These deliberately
artificial variants are never seeded into the demo.

## Metrics and methodology

The runner calls existing pure `rank_outfits`; it does not duplicate candidate
generation or scoring. Independent checks inspect returned records:

- **Ownership validity:** appearances matching both a supplied ID and complete
  record / all returned item appearances.
- **Hard-constraint validity:** appearances meeting season AND occasion AND
  inclusive formality range / returned appearances.
- **Outfit-structure validity:** distinct-item outfits containing exactly ordered
  top + bottom + footwear, or dress + footwear / returned outfits.
- **Scenario expectations:** passed declared expectations / expectations, mixing
  invariants, presence/exclusion, exact ordering/counts, and empty results.
- **Preference sensitivity:** ranking reversals plus exact component and total
  score deltas / the three preference scenarios.
- **Determinism:** full ordered response matches both an identical rerun and
  reversed wardrobe input order / scenarios.
- **No-result correctness:** empty recommendations and zero candidates in
  intentionally incomplete scenarios / such scenarios.

Requests use limit ten. Candidate counts cover all combinations evaluated by
Task H; validity counts cover only **returned top-k** outfits, not unreturned
candidates. Repeated item use across outfits counts as repeated appearances.
Empty denominators are null/N/A, not 100%. The empty case is assessed through
explicit no-result and eligible-count expectations. Percentages are descriptive
fractions, not statistical confidence estimates.

## Run the deterministic evaluation

From `backend/`, with the existing Python environment activated:

~~~powershell
python scripts/evaluate_recommender.py
python scripts/evaluate_recommender.py --json-output evaluation/results/baseline.json
~~~

No server, database, images, API key, OpenAI client, or network is needed.
Dataset lookup is anchored to the script, not the current directory.
Exit status is zero on success and nonzero on failed expectations/invariants.

JSON includes version, scenario/context, candidate/eligible counts, logical
top outfit, ordered outfits/scores/breakdowns, baseline ordering, expectations,
pass flags, and aggregate metrics. No machine-specific paths or real user
records are included. Timestamps are omitted so repeated reports are identical.
Output uses exclusive creation: choose a fresh filename for another run.
`backend/evaluation/results/` is ignored; the reviewed baseline below is the
intentional persistent record, not a transient JSON artifact.

## Actual deterministic baseline — 2026-10-11

Executed locally against frozen Task H, dataset version 1.0.

| Scenario | Candidates | Top logical outfit | Score | Result |
| --- | ---: | --- | ---: | --- |
| A | 8 | light_blue_shirt, navy_chinos, brown_loafers | 7.5 | Pass |
| B | 16 | black_tshirt, blue_jeans, white_sneakers | 9 | Pass |
| C | 30 | gray_sweater, navy_chinos, brown_loafers | 9 | Pass |
| D | 1 | athletic_tshirt, athletic_shorts, running_shoes | 6.5 | Pass |
| E | 3 | light_blue_shirt, black_dress_pants, black_dress_shoes | 7.5 | Pass |
| F | 0 | None | N/A | Pass |
| G | 2 | white_oxford, navy_chinos, brown_loafers | 11.5 | Pass |
| H | 2 | striped_sweater, navy_chinos, brown_loafers | 9 | Pass |
| I | 2 | striped_sweater, black_dress_pants, brown_loafers | 10 | Pass |
| J | 3 | light_blue_shirt, navy_chinos, brown_loafers | 0 | Pass |

Ten runs produced 67 candidate evaluations, 41 returned outfits, and 121 item
appearances. Counts include repeated combinations across scenarios.

| Metric | Actual result |
| --- | --- |
| Ownership validity | 121/121 (100%) |
| Hard-constraint validity | 121/121 (100%) |
| Outfit-structure validity | 41/41 (100%) |
| Scenario expectations | 20/20 (100%) |
| Preference sensitivity | 3/3 (100%) |
| Determinism | 10/10 (100%) |
| No-result correctness | 1/1 (100%) |
| Overall scenarios | 10/10 passed |

No scenario failures or production correctness issues were observed. The blue
shirt wins the interview baseline through the ID tie-break, not because blue is
more professional. Formal-event separates can outrank dresses because Task H
sums raw components across different outfit sizes. These documented behaviors
were not changed for the evaluation.

## Safe demo wardrobe

From `backend/`:

~~~powershell
python scripts/seed_demo_data.py
# Stop any server using the demo database before resetting:
python scripts/seed_demo_data.py --reset
~~~

The seeder ignores application database/upload environment settings. Its exact
allowlisted targets, relative to this checkout, are:

- Database: `backend/data/demo/ai_stylist_demo.db`
- Images: `backend/data/demo/uploads/`
- Ownership marker: `backend/data/demo/.ai-stylist-demo`

Existing Alembic migrations run in a separate process with an explicit demo URL.
Existing image/clothing/profile services create 19 original labeled PNGs using
Pillow. No external pictures/fonts are downloaded; `test images` is untouched.
Core metadata and IDs reproduce the fixture. UUID image names and timestamps
can differ after reset: reproducibility means the same metadata and ranking,
not byte-identical database files.

The singleton demo profile is:

- Preferred colors: gray, navy, white.
- Disliked colors: orange.
- Common occasions: casual, dinner, interview, work.
- Hair / eye colors: brown / brown.
- Style: “Simple polished everyday clothing.”
- Design: “Solid colors and subtle trim.”

Only color preferences affect Task H. The demo profile applies to all UI
requests, unlike profile-free evaluation scenarios A–E, so scores/order may differ.

### Reset safeguards and recovery

There is no arbitrary target-path CLI option. Exact paths, resolved destinations,
symlinks/junctions, and hard-linked files are checked. Existing unmarked state is
rejected even with `--reset`. Existing marked demo data require the explicit
reset flag; rerunning without it does not append duplicates.
Unexpected root files, SQLite sidecars, nested upload directories, and
non-generated upload filenames cause refusal before reset.

Reset commits deletion of demo clothing/profile rows first, including association
cascades. Only afterwards does it remove checked flat demo image files.
**There is no recursive directory deletion.** Interrupted cleanup/seeding can
leave a partial demo: stop its server, investigate any safety refusal, then
rerun `--reset`. Do not disable safeguards or put real wardrobe data there.
Reset destroys demo edits; preserve anything wanted before using it.

Stop the demo server before reset. This is a local utility, not a concurrent
write or hostile-filesystem service. The normal database/uploads are never
opened for writing by the seeder. Tests use a sentinel development database and
private upload with conflicting ambient configuration; local validation also
compares actual development-data hashes before/after.

### Launch the isolated demo

Open a **new PowerShell terminal**, activate the backend environment, and run
from `backend/` after seeding:

~~~powershell
$env:AI_STYLIST_DATABASE_URL = 'sqlite:///./data/demo/ai_stylist_demo.db'
$env:AI_STYLIST_UPLOAD_DIRECTORY = './data/demo/uploads'
$env:AI_STYLIST_OPENAI_API_KEY = ''
python -m uvicorn app.main:app --port 8000
~~~

Process settings override the existing backend `.env`; do not overwrite that
file. Close this terminal when finished to return to ordinary configuration.
If 8000 is occupied, stop the appropriate server yourself or choose another port
and update the frontend's `VITE_API_BASE_URL` accordingly.

In another terminal, run `npm run dev` from `frontend/` using its existing
backend-origin configuration. Try A–E contexts in manual Recommendations.
Wardrobe, preferences, images, and manual recommendations work without OpenAI.
The empty key intentionally disables AI requests for this demo.

For migration validation of only demo data, use the same environment and run
`alembic upgrade head` and `alembic check`. No Task K migration is generated;
the existing head remains `b28413d91c72`.

## AI interpretation: specification only

`backend/evaluation/ai_interpretation_cases.json` contains four synthetic cases:

1. Professional, not-too-formal software interview: interview; exactly 3–4.
2. Going for a run: exercise; accepted pairs 1–1 or 1–2.
3. Black-tie gala: formal_event; accepted pairs 4–5 or 5–5.
4. Nice but relaxed dinner: dinner; accepted pairs 2–3 or 3–3.

Pairs are explicit accepted outputs, not an unspecified tolerance. Tests validate
them against current schemas but do not measure model accuracy.

**Live AI evaluation was not executed. No AI accuracy, schema success rate,
latency, or provider failure rate is claimed.** The optional paid runner is
deferred; no live-evaluation script/flag is added. Neither offline runner nor
seeder calls the interpreter. Pytest still blocks unmocked OpenAI clients.

A future separately authorized live experiment should measure occasion exact
matches, acceptable ranges, and schema-valid outputs over attempted prompts,
with failures visible. The later OpenAI hardening provides allowlisted internal
failure categories and an opt-in connectivity/structured-output diagnostic;
the browser still receives a generic error. These smoke checks do not measure
accuracy over this dataset. Record dataset version/model/repetition
policy, never credentials or sensitive provider metadata.

Separating examples from explicit success criteria follows the
[OpenAI evaluation guidance](https://developers.openai.com/api/docs/guides/evaluation-getting-started).
This project uses local JSON, not the hosted Datasets/Evals service.

## Automated validation — 2026-10-11

- Backend: 408 tests passed with warnings treated as errors; no skips.
- Frontend regression: 100 tests passed; production build passed.
- Compilation: `python -m compileall app tests scripts` passed.
- Existing Alembic migrations upgraded the isolated demo to `b28413d91c72`;
  `alembic check` found no new upgrade operations.
- Actual demo creation and reset both succeeded. SHA-256 hashes of the normal
  development database and all 14 existing upload files were unchanged.
- The inaccessible existing pytest cache was bypassed using an external
  temporary cache. Windows denied symlink creation, so the redirect safety test
  used a real directory junction instead; that test passed.

## Limitations of these results

- Small synthetic wardrobe and hand-authored cases, not a representative
  benchmark, randomized experiment, or held-out fashion corpus.
- Heuristic color/formality scoring and size-dependent raw totals.
- Constraint validity relies on correct manual clothing metadata and does not
  fully measure subjective fashion quality.
- Validity denominators cover returned top-k, not all candidates.
- No large-scale user study or demonstrated user-satisfaction benefit yet.
- No live LLM accuracy evidence; report it separately from deterministic correctness.
- No new scoring, ML training, weather, history, feedback, accessory composition,
  or user-facing feature is introduced.
