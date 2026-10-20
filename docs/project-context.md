# AI Stylist — Project Context

## Purpose of this document

This file summarizes the approved project proposal in a compact form for use by developers and coding agents working in this repository. It should be treated as a project-context reference, not as a replacement for the full proposal.

When implementation details are not explicitly defined here, do not assume they are fixed. Prefer the simplest design that preserves the project goals and document important decisions in the repository.

## Project title

**AI Stylist / AI-Powered Personal Wardrobe Assistant**

## Project summary

The project aims to build a personalized wardrobe assistant that recommends outfits using clothing the user already owns.

The system is intended to address a common problem: users may own many clothing items but still have difficulty deciding what to wear for a particular occasion. Existing virtual closet systems often focus on wardrobe organization, while many fashion recommendation systems focus on suggesting new products to purchase. This project instead emphasizes better use of the user's existing wardrobe.

The system should combine structured wardrobe data, user-specific preferences, contextual information, and AI-assisted recommendation features to produce personalized outfit suggestions.

## Core problem

The main problem is the lack of an intelligent wardrobe assistant that can:

- recommend outfits using only items already owned by the user;
- consider personal style and appearance-related preferences;
- account for context such as occasion, weather, season, and formality;
- help users understand how well their wardrobe covers their needs;
- identify redundant or missing clothing types;
- support purchase decisions by comparing a possible new item against the existing wardrobe.

The project is motivated by inefficient wardrobe utilization, repeated use of only a small portion of owned clothing, unnecessary purchases, and difficulty discovering useful outfit combinations.

## Core design principle

**Outfit recommendations must be constrained to clothing items stored in the user's wardrobe.**

The primary purpose of the system is not to recommend products from an external store. It is to help the user make better use of clothing already owned.

## Major project goals

### Goal 1 — Virtual wardrobe database and management

Create the foundation of the system by allowing users to store and manage clothing items.

Required capabilities:

- define a database schema for clothing items and their attributes;
- upload clothing items to the virtual wardrobe;
- view, edit, delete, and search clothing items;
- browse or filter the wardrobe by category or attributes.

Important clothing attributes described in the proposal include:

- category;
- color;
- season;
- formality level;
- occasion;
- image path or image information;
- optional user notes.

### Goal 2 — User customization profile

Collect and store user-specific information that can be used to personalize recommendations.

The customization questionnaire should support information such as:

- preferred colors;
- disliked colors;
- preferred clothing styles;
- common dressing occasions;
- hair color;
- eye color;
- design preferences.

The questionnaire responses should be converted into structured preference attributes and stored in a user profile. Users should be able to update the profile when their preferences change.

### Goal 3 — AI-assisted outfit recommendation

Develop the main recommendation functionality using clothing from the user's wardrobe.

The system should consider:

- clothing category;
- color compatibility;
- season;
- occasion;
- formality;
- weather where applicable;
- personal preferences from the customization profile.

Required capabilities include:

- define outfit recommendation rules;
- select compatible wardrobe items;
- support natural-language outfit requests;
- generate short explanations for recommendations;
- test recommendations using sample wardrobes and different scenarios.

Example user requests may include:

- interview;
- date;
- school;
- work;
- casual event;
- casual dinner;
- seasonal or weather-related situations.

### Goal 4 — Wardrobe analysis and purchase decision support

Provide wardrobe-level analysis that supports both recommendation quality and clothing purchase decisions.

The system should be able to analyze:

- category distribution;
- color distribution;
- season coverage;
- occasion coverage;
- formality distribution.

Expected functionality includes:

- wardrobe summaries;
- detection of overrepresented clothing types;
- detection of possible wardrobe gaps;
- detection of highly similar or redundant items;
- comparison of a potential new clothing item with the user's current wardrobe;
- a decision such as useful, redundant, or partially useful.

Wardrobe analysis should be treated as a supporting part of the recommendation module rather than as a completely independent system.

## Proposed system components

The proposal identifies four primary components:

1. **Virtual wardrobe database**
2. **User customization profile**
3. **AI-assisted recommendation engine**
4. **User interface**

A simplified system flow is:

```text
User uploads clothing
        ↓
Virtual wardrobe database
        ↓
User completes customization profile
        ↓
Structured user preferences
        ↓
User submits outfit request
        ↓
Recommendation engine
        ↓
Rule-based filtering + preference constraints
        ↓
AI-assisted interpretation/explanation
        ↓
Recommended outfit using owned clothing
```

## Recommendation strategy

The proposal specifies a **hybrid recommendation approach**.

### Stage 1 — Rule-based filtering

Filter or prioritize wardrobe items according to the request context.

Examples:

- interview → formal or business-appropriate items;
- summer → warm-weather clothing;
- casual event → casual items.

### Stage 2 — User preference constraints

Apply the user's structured customization profile.

Examples:

- prefer dark colors → prioritize dark items;
- dislike bright colors → avoid bright items when possible;
- prefer minimalist designs → favor simpler combinations.

### Stage 3 — AI-assisted natural-language layer

An AI-assisted component may be used to:

- interpret natural-language user requests;
- extract contextual information;
- produce a short explanation of why the recommended outfit is appropriate.

The AI layer should not bypass the wardrobe constraint. Recommended clothing must still come from the stored wardrobe.

## Wardrobe data strategy

During the prototype stage, clothing metadata may be entered manually to improve reliability.

The proposal permits optional computer-vision assistance if time allows, for example:

- dominant color detection;
- clothing category classification.

Computer vision is therefore an enhancement rather than a prerequisite for the core prototype.

Possible technologies mentioned in the proposal include OpenCV and pretrained models.

## Technical environment from the proposal

The proposal intentionally leaves several implementation technologies open.

Possible tools include:

- Python or JavaScript for application development;
- SQLite or PostgreSQL for database management;
- HTML, CSS, JavaScript, React, Streamlit, or another suitable UI framework;
- image storage for clothing photos;
- optional OpenCV or pretrained computer-vision models;
- optional large language model API for natural-language interpretation and recommendation explanations.

### Important

These are candidate technologies, not fixed requirements. Do not assume a specific framework, database, cloud provider, or model unless that decision has been documented separately in the repository.

## Expected user workflows

### Add clothing

1. User uploads a clothing image.
2. Clothing attributes are entered or detected.
3. Item is stored in the wardrobe database.
4. User can later edit, delete, search, or filter the item.

### Create customization profile

1. User completes the preference questionnaire.
2. Responses are converted into structured attributes.
3. Structured preferences are saved in the profile.
4. User can update the profile later.

### Request an outfit

1. User enters a natural-language or structured request.
2. System determines context such as occasion, season, weather, and formality.
3. System filters eligible wardrobe items.
4. User preferences are applied.
5. Compatible items are selected.
6. System returns an outfit and a short explanation.

### Analyze wardrobe

1. System summarizes wardrobe composition.
2. System identifies possible gaps and redundancies.
3. Results may improve recommendation logic.

### Evaluate a potential purchase

1. User describes or enters attributes for a possible new item.
2. System compares the item with the existing wardrobe.
3. System identifies similarity, redundancy, or missing coverage.
4. System reports whether the item appears useful, redundant, or partially useful.

## Evaluation criteria

The proposal states that testing should use sample wardrobes and user scenarios.

Recommendation quality should be evaluated using criteria such as:

- **appropriateness** — is the outfit suitable for the requested situation?;
- **personalization** — does it reflect the user's preferences?;
- **usefulness** — is the recommendation practically helpful?;
- **wardrobe compliance** — does it use only clothing actually stored in the user's wardrobe?.

Testing should include:

- unit testing of individual functions;
- integration and system testing;
- scenario-based testing;
- sample wardrobe testing;
- user feedback where applicable.

## Expected project artifacts

The proposal expects the project to produce:

- complete source code;
- a working software prototype;
- wardrobe and profile database schema/files;
- sample wardrobe data;
- test cases;
- evaluation results;
- user manual;
- final report;
- final software demonstration and presentation.

The completed prototype should demonstrate at least:

- clothing item upload;
- wardrobe management;
- user customization profile creation;
- outfit recommendation;
- wardrobe analysis.

## Proposal development schedule

### Requirements and literature review

**July 1 – July 15, 2026**

Research existing systems, recommendation methods, computer-vision techniques, functional requirements, non-functional requirements, user scenarios, and limitations.

### System and database design

**July 16 – August 7, 2026**

Design:

- system architecture;
- database schema;
- customization questionnaire;
- recommendation workflow;
- user-interface structure.

### Code and unit testing

**August 8 – September 7, 2026**

Implement:

- wardrobe database;
- item upload and management;
- customization profile;
- outfit recommendation;
- basic wardrobe intelligence;
- unit tests.

### Integration and system testing

**September 7 – October 7, 2026**

Combine all major components and verify complete user workflows.

### Evaluation and user feedback

**September 25 – October 15, 2026**

Evaluate recommendations using sample wardrobes and scenarios.

### User manual

**October 8 – October 15, 2026**

Document the main user workflows.

### Final report

**October 8 – October 22, 2026**

Document background, related work, system design, implementation, evaluation, limitations, and future work.

### Final demonstration and presentation

**November 1 – November 8, 2026**

Prepare the final demonstration and presentation of the completed system.

## Implementation priorities

When deciding what to build next, preserve the dependency order implied by the proposal:

```text
1. Wardrobe data model and management
        ↓
2. User customization profile
        ↓
3. Rule-based recommendation foundation
        ↓
4. Natural-language / AI-assisted layer
        ↓
5. Wardrobe analysis and purchase support
        ↓
6. Optional computer-vision enhancements
```

A feature should generally not depend on optional AI or computer-vision functionality when a reliable structured-data implementation can satisfy the core project requirement.

## Non-goals / scope boundaries

Unless the project is intentionally expanded later, do not redesign the system primarily as:

- an online clothing store;
- an external product recommender;
- a virtual try-on system;
- a generic fashion chatbot unrelated to the user's wardrobe.

Virtual try-on and advanced image understanding may be relevant related technologies, but they are not the central objective of this proposal.

## Guidance for coding agents

When working in this repository:

1. Read this file before making substantial architectural changes.
2. Preserve the central constraint that recommendations come from the user's stored wardrobe.
3. Prefer structured wardrobe and preference data over fragile AI-only inference.
4. Keep recommendation logic testable and separable from natural-language generation.
5. Treat AI/LLM functionality as an assisting layer, not as the sole source of recommendation decisions.
6. Treat computer vision as optional unless explicitly promoted to a required feature later.
7. Avoid introducing unnecessary infrastructure before the core prototype works.
8. Add tests for important recommendation and wardrobe-management behavior.
9. Document architectural or technology decisions that go beyond what the proposal specifies.
10. Keep this file updated when the project's confirmed scope or architecture changes.

## Confirmed prototype profile architecture

The current prototype is single-user with no authentication or accounts. It has one persistent preference profile (internal singleton ID), managed through GET/PUT `/api/v1/profile` and a React Preferences screen. Preferred/disliked clothing colors and common occasions use normalized controlled-value associations; hair/eye colors and style/design preferences are optional free text. PUT replaces all editable values. These preferences are stored for future recommendations; Task G does not implement recommendation logic or interpret free text.

## Confirmed deterministic recommendation foundation (Task H)

The backend recommendation endpoint uses explicit season, occasion, and formality hard filters over stored wardrobe records, followed by deterministic candidate generation and profile-color-aware additive scoring. Core outfits are top/bottom/footwear or dress/footwear. Scoring and ID-based tie-breaking are documented in README; pure algorithm tests and API tests cover explainability, ownership, and read-only behavior. Results are computed, not persisted, and no schema change or recommendation UI is introduced. LLM interpretation/explanation comes later and must never be the authority for wardrobe ownership or override hard eligibility constraints.

## Confirmed hybrid interpretation architecture (Task J)

The React Recommendations screen retains Task I's manual structured form and adds a separate optional natural-language form. The user selects season and result count explicitly. FastAPI's new POST `/api/v1/ai/recommendations` sends only the request text, controlled occasion/formality guidance, and the output schema to the official OpenAI Responses API. Structured Outputs and Pydantic constrain the interpretation to occasion, ordered 1–5 formality bounds, and a short context summary. Model configuration is backend-only, defaulting to `gpt-6-luna` with an environment override; the API key is optional and secret.

The Task J sequence is: text → AI interpretation → validated context plus user-selected season/count → unchanged Task H `recommend_outfits` service → ranked owned-wardrobe items and deterministic score breakdown. The interpretation call never receives stored wardrobe or profile data. Task L extends this sequence with a separate limited-metadata explanation call described below; neither call can construct candidates, override hard filters, score, or rank. The browser uses the same result-card component in both modes. Profile-color scoring remains local.

Every AI request is stateless with provider response storage disabled; no prompts, interpretations, conversations, usage records, or recommendation history are stored by the application. Provider data-retention policies still apply to submitted text. Missing keys and upstream/invalid-output failures affect only the AI endpoint and return safe unavailability guidance; manual recommendations remain independently usable. Task J adds no migration, weather/location inference, AI outfit explanation, or second provider call.

## Confirmed evaluation and demonstration framework (Task K)

Task K adds a controlled, versioned JSON evaluation suite over the unchanged pure
Task H engine, with independent output-validity checks and preference-ranking
comparisons. Synthetic demo data and original local placeholder images are
isolated in `backend/data/demo/`, with exact path restrictions and explicit
reset consent. Database state remains authoritative before demo image cleanup.
Task H/Task J production behavior, schema, and dependencies remain unchanged.
Live LLM interpretation accuracy is reported separately from deterministic
correctness; the interpretation specification has not been run against a live
API. Confirmed methodology and baseline evidence are in `docs/evaluation.md`.

## Confirmed AI explanation architecture (Task L)

After interpretation and the unchanged Task H engine finish, a separate
`ai_explainer` service explains only the selected outfits in one batched Responses
Structured Outputs request. Empty results skip the call; manual recommendations
never invoke either AI service. The existing configurable model remains
`gpt-6-luna` by default. Both calls use `store=False`, no retries, and the configured
per-call timeout. Interpretation is capped at 2048 output tokens; explanation at
4096. There is no background generation, persistence, schema migration, or new
dependency. Two sequential calls can increase latency and cost.

The existing AI endpoint adds `explanation_status` and rank-keyed `explanations`,
without changing Task H response schemas. Exactly one bounded, nonblank text
(maximum 1200 characters) is required for each returned integer rank; duplicate,
missing, extra or invalid entries reject the entire batch. Provider ordering is
not trusted. Success is `available`; provider/validation failure is `unavailable`
with an empty list and HTTP 200 retaining the exact deterministic results.
Empty outfits return `not_applicable`. Initial interpretation failure remains
sanitized 503. Logs expose allowlisted categories only.

This deliberately expands Task J's privacy boundary only for the explanation
stage. It sends the request, occasion/season/formality context, rank/type, selected
clothing names/categories/colors/formality, scores/breakdowns, and relevant saved
preferred/disliked colors. An explicit payload builder excludes item IDs, images,
image metadata/paths, notes, unselected wardrobe items, full profiles, hair/eye
colors, style/design text, database details and internal paths. User-entered
descriptions/names remain potentially sensitive; the UI explains their use.
Provider retention policies apply despite `store=False`.

Explanations are additional plain text on the shared recommendation cards;
deterministic scores remain visible. Failure is nonblocking, manual mode is
independent, and leaving/changing context prevents stale display. Browser abort
does not guarantee cancellation of provider processing or charges.
Prompt constraints prohibit invented items, purchases, unsupported materials,
visual claims and private reasoning; user descriptions/names are data, not
instructions. Structural validation does not prove semantic truth.
[Explanation review examples and rubric](explanation-evaluation.md) are separate
from the unchanged Task K deterministic dataset, evaluator, and metrics.
No AI accuracy is inferred from mocked tests.

## Open implementation decisions

The proposal does **not** definitively select the following, so they should remain explicit engineering decisions:

- backend framework;
- frontend framework;
- SQLite vs. PostgreSQL;
- ORM or database-access strategy;
- authentication/user-account strategy;
- image-storage strategy;
- weather-data source;
- future LLM model changes (Task J selects OpenAI Responses with a configurable model);
- computer-vision model;
- deployment platform;
- exact recommendation scoring algorithm;
- exact representation of multi-valued attributes such as occasions, seasons, and style preferences.

Record these choices when they are made instead of silently assuming them.

---

**Primary source:** `Proposal-AI Stylist` graduate project proposal, dated June 5, 2026.
