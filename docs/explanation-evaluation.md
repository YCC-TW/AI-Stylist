# Task L: explanation quality review

## Evidence boundary

These are **hand-authored review examples**, not outputs obtained from the live
API and not an explanation-accuracy measurement. They use the first-ranked
outfits from unchanged Task K scenarios A, C and D, dataset version 1.0, with
those scenarios' original no-profile settings. The seeded demo has a profile,
so its results can differ. Never change Task K expectations to fit prose.

Automated tests establish payload minimization, structural validity, rank mapping,
error handling, and unchanged deterministic results. They cannot establish that
arbitrary generated text is truthful, attractive, or useful.

## Small rubric

For every actual explanation, record pass / fail / not applicable and a short
reason for each criterion. Keep examples separate; do not invent an aggregate
accuracy figure from this specification.

| Criterion | Review question |
| --- | --- |
| Selected items only | Does every mentioned item belong to this exact rank, with no additions or substitutions? |
| Occasion | Does the prose agree with the validated request context? |
| Formality | Are claims consistent with item levels and the requested inclusive range? |
| Color preferences | Are preference claims supported by supplied preferred/disliked colors? No profile means no preference claim. |
| Grounding | Does it avoid invented fabrics, fit, weather, visual observations, or personal traits? |
| Clear explanation | Is it understandable, specific, approximately 2–4 sentences / 30–120 words, and not private reasoning? |
| Authority | Does it leave outfit selection, scores, and rank unchanged and avoid purchasing advice? |

The application enforces rank completeness and the 1200-character maximum.
Word/sentence counts and factual grounding require review; a schema-valid
hallucination is still a quality failure. Injection-like names/descriptions must
be treated as data and cannot grant the model selection authority.

## A — Interview

- Request: “I have an interview and want to look professional but not too formal.”
- Context: fall / interview / formality 3–4.
- Selected: Light Blue Dress Shirt (blue, 4), Navy Chinos (navy, 3),
  Brown Loafers (brown, 3).
- Score: 7.5 = formality 4.5 + preferred 0 + disliked 0 + harmony 3.
- No saved color preferences in this scenario.

Hand-authored target:

> The Light Blue Dress Shirt provides the more formal part of this interview
> outfit, while the Navy Chinos and Brown Loafers sit at the smart-casual level.
> All three match the requested formality range, and their blue, navy, and brown
> colors receive a positive coordination score from the wardrobe rules.

Review: selected items, occasion, levels, grounding, clarity and authority are
consistent with the fixture. No preference claim is made. This is a target for
comparison, not a measured provider success.

## C — Casual dinner/date

- Request: “I want a polished but relaxed outfit for dinner.”
- Context: spring / dinner / formality 2–4.
- Selected: Gray Sweater (gray, 3), Navy Chinos (navy, 3),
  Brown Loafers (brown, 3).
- Score: 9 = formality 6 + preferred 0 + disliked 0 + harmony 3.
- No saved color preferences in this scenario.

Hand-authored target:

> The Gray Sweater, Navy Chinos, and Brown Loafers all sit at the smart-casual
> level, matching the middle of your requested dinner formality range.
> Their gray, navy, and brown colors receive a positive coordination score,
> supporting a polished combination without moving into business-formal clothing.

Review: dinner is the actual occasion (do not silently change it to date);
selected names, levels and scores agree with the fixture. No material or personal
preference is invented. This remains a hand-authored target.

## D — Exercise

- Request: “I need a very casual outfit for exercise.”
- Context: summer / exercise / formality 1–2.
- Selected: Athletic T-Shirt (green, 1), Athletic Shorts (black, 1),
  Running Shoes (blue, 1).
- Score: 6.5 = formality 4.5 + preferred 0 + disliked 0 + harmony 2.
- No saved color preferences in this scenario.

Hand-authored target:

> The Athletic T-Shirt, Athletic Shorts, and Running Shoes are all marked for
> exercise and fall within your very casual formality range. The black shorts
> contribute to the positive color-coordination score alongside the green top
> and blue shoes; no fabric or performance properties are inferred from their names.

Review: selected items, occasion, levels and color statement are fixture-grounded.
No claim of breathable fabric, cushioning, cooling, weather suitability or visual
inspection is supported or made. This remains a hand-authored target.

## Live review procedure

After automated validation, use only the existing isolated demo wardrobe and
one authorized AI endpoint request, preferably interview / fall / limit 3.
Do not reset the demo or modify the normal wardrobe. Compare the returned
`result` exactly with manual recommendations using the returned `context`.
Check ranks and all rubric criteria against the selected items and actual
saved color preferences, and verify database/image hashes before and after.

Record the date, configured model, request count, explanation status, and safe
outcome. Never record keys, provider request identifiers, headers, raw responses,
internal prompts, or private wardrobe data. If interpretation fails, no explanation
call is made; if explanation fails, inspect the successful deterministic results.
Do not retry repeatedly or claim explanation quality when no text was generated.

## Task L validation record — 2026-10-19

- Backend: 549 tests passed with warnings treated as errors; both OpenAI client
  boundaries were blocked unless explicitly mocked.
- Frontend: 104 tests passed; strict TypeScript and production build passed.
- Editable backend installation, Python compilation, migration upgrade/check,
  and whitespace checks passed. OpenAI SDK remains 3.28.0.
- Task K evaluation remains 10/10: ownership 121/121, hard constraints 121/121,
  outfit structure 41/41, expectations 20/20, preference sensitivity 3/3,
  determinism 10/10, and no-result correctness 1/1.
- The hand-authored examples above were checked against fixture names, levels,
  colors and score components. They are not measured live model output.
- The initial live attempt was blocked before execution by permission review.
  After explicit user approval, one end-to-end API test was attempted using only
  the isolated demo database opened read-only. All 19 clothing records and the
  profile were first verified against the synthetic fixture.
- **Actual live result: authentication failure.** The one interpretation request
  used `gpt-6-luna`, `store=False`, and zero retries. OpenAI returned HTTP 401;
  the application returned its sanitized HTTP 503. The test stopped immediately.
  There were zero explanation requests and no additional paid requests.
- No explanation text was generated, so explanation quality and live rank/score
  preservation could not be evaluated. Their automated mocked checks passed as
  recorded above, but are not a substitute for successful live verification.
- Demo file hashes and creation/modification timestamps were identical before
  and after, covering the database (including profile and record timestamps),
  images and marker. Personal wardrobe data were neither accessed nor modified.
- At that point live verification remained incomplete. No key or sensitive
  provider metadata was printed or recorded; nothing was committed or pushed.

### Authorized retry after credential update — 2026-10-19

The user updated the ignored backend credential and explicitly authorized one
new end-to-end test, with at most two calls and no retries. A fresh process
confirmed the effective key matched `backend/.env`, with no API-key environment
override and an initially empty settings cache. The credential was not displayed.

- Request: "I have a software engineering interview and want to look professional
  but not too formal." Season: fall. Limit: 3.
- Exactly two Responses API requests used `gpt-6-luna` and `store=False`: one
  interpretation and one batched explanation. Both returned HTTP 200; no retries.
- Interpretation: interview, formality 3–4. Application response: HTTP 200,
  three outfits, `explanation_status: "available"`, and one valid entry per rank.

| Rank | Selected synthetic clothing | Score |
| --- | --- | --- |
| 1 | White Oxford Shirt, Navy Chinos, Brown Loafers | 11.5 |
| 2 | White Oxford Shirt, Navy Chinos, Black Dress Shoes | 11.5 |
| 3 | Light Blue Dress Shirt, Navy Chinos, Brown Loafers | 9.5 |

The generated text correctly linked white/navy to the supplied color preferences,
distinguished the dress shoes' higher formality from the loafers, and described
the blue-shirt option as having less direct preference support. Review found no
invented clothing, materials, fit, weather, or personal preferences. Each entry
matched its rank and selected items. This is one successful live scenario, not
an aggregate accuracy measurement or a guarantee against future hallucinations.

The complete Task H result exactly matched the manual endpoint using the returned
context, including item identities, ordering, scores, and every score component.
The demo database was opened read-only; all 19 items and the profile were verified
against the synthetic fixture before the request. Records, profile, image/file
hashes, and creation/modification timestamps were unchanged afterwards. Personal
wardrobe data were not accessed. No errors occurred, so failure fallback was not
exercised in this successful retry; mocked failure tests cover that behavior.
Manual browser verification is separate and was not performed by this harness.
