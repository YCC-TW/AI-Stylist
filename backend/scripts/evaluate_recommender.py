"""Offline, database-free evaluation of the unchanged Task H pure engine."""
import argparse
import json
from pathlib import Path
import sys

# Support both direct execution and pytest imports without package installation changes.
BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.clothing_item import ClothingItemRead, ClothingItemUpdate
from app.schemas.recommendation import RecommendationRequest, RecommendationResponse
from app.schemas.user_profile import UserProfileWrite
from app.services.recommendations import rank_outfits

DATASET = BACKEND / "evaluation" / "recommendation_cases.json"
EXPECTATION_FIELDS = {
    "nonempty": set(), "empty": set(),
    "contains": {"item"}, "excludes": {"item"},
    "candidate_count": {"value"}, "eligible_count": {"value"},
    "all_scores": {"value"}, "exact_order": {"outfits"},
    "preference_change": {"winner", "loser", "component", "delta", "baseline_first"},
}


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str = Field(min_length=1)
    name: str = Field(min_length=1)
    context: RecommendationRequest
    wardrobe: list[str] | None = None
    overrides: dict[str, dict] = Field(default_factory=dict)
    profile: UserProfileWrite | None = None
    expectations: list[dict] = Field(min_length=1)


class Dataset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str
    item_defaults: dict
    items: list[dict] = Field(min_length=1)
    demo_profile: UserProfileWrite
    scenarios: list[Scenario] = Field(min_length=1)


def load_dataset(path: Path = DATASET) -> Dataset:
    data = Dataset.model_validate_json(path.read_text(encoding="utf-8"))
    wardrobe = build_wardrobe(data)
    slugs = [row["slug"] for row in data.items]
    ids = [item.id for item in wardrobe.values()]
    if len(slugs) != len(set(slugs)) or len(ids) != len(set(ids)):
        raise ValueError("Item logical identifiers and numeric IDs must be unique.")
    if len({case.slug for case in data.scenarios}) != len(data.scenarios):
        raise ValueError("Scenario identifiers must be unique.")
    for case in data.scenarios:
        available = set(slugs if case.wardrobe is None else case.wardrobe)
        if not available <= set(slugs):
            raise ValueError("Scenario references unknown wardrobe items.")
        if case.wardrobe is not None and len(available) != len(case.wardrobe):
            raise ValueError("Scenario wardrobe must not contain duplicates.")
        if not set(case.overrides) <= available:
            raise ValueError("Overrides must refer to supplied scenario items.")
        for changes in case.overrides.values():
            ClothingItemUpdate.model_validate(changes)
        build_wardrobe(data, case)  # Validate merged, overridden read schemas too.
        for expectation in case.expectations:
            kind = expectation.get("kind")
            if kind not in EXPECTATION_FIELDS:
                raise ValueError("Unknown expectation kind.")
            if set(expectation) != EXPECTATION_FIELDS[kind] | {"kind"}:
                raise ValueError(f"Incorrect fields for expectation: {kind}")
            refs = []
            if kind in {"contains", "excludes"}:
                refs = [expectation["item"]]
                # Excluded items may be known globally but omitted from a subset.
                if not set(refs) <= set(slugs):
                    raise ValueError("Unknown expectation item.")
                continue
            if kind == "exact_order":
                refs = [slug for outfit in expectation["outfits"] for slug in outfit]
            if kind == "preference_change":
                if case.profile is None:
                    raise ValueError("Preference scenarios require a profile.")
                if expectation["component"] not in {"preferred_colors", "disliked_colors"}:
                    raise ValueError("Invalid preference component.")
                refs = expectation["winner"] + expectation["loser"] + expectation["baseline_first"]
            if not set(refs) <= available:
                raise ValueError("Expected outfit references an unavailable item.")
            if kind in {"candidate_count", "eligible_count"}:
                value = expectation["value"]
                if type(value) is not int or value < 0:
                    raise ValueError("Expected counts must be nonnegative integers.")
            if kind in {"all_scores", "preference_change"}:
                value = expectation["value" if kind == "all_scores" else "delta"]
                if type(value) not in (int, float):
                    raise ValueError("Expected score/delta must be numeric.")
    return data


def build_wardrobe(data: Dataset, case: Scenario | None = None) -> dict[str, ClothingItemRead]:
    records = {}
    for row in data.items:
        slug = row["slug"]
        if not isinstance(slug, str) or not slug or any(
            char not in "abcdefghijklmnopqrstuvwxyz0123456789_" for char in slug
        ):
            raise ValueError("Item slugs must use lowercase letters, digits, and underscores.")
        values = data.item_defaults | {key: value for key, value in row.items() if key != "slug"}
        if type(values["id"]) is not int or values["id"] <= 0:
            raise ValueError("Evaluation IDs must be positive integers.")
        if case is not None:
            if case.wardrobe is not None and slug not in case.wardrobe:
                continue
            values |= case.overrides.get(slug, {})
        records[slug] = ClothingItemRead.model_validate(values)
    return records


def rate(passed: int, total: int) -> dict:
    # Empty output is not evidence for 100% validity.
    return {"passed": passed, "total": total,
            "percent": round(100 * passed / total, 2) if total else None}


def measure_output(
    wardrobe: list[ClothingItemRead], context: RecommendationRequest,
    result: RecommendationResponse,
) -> dict:
    """Independent invariants, deliberately not reusing the engine's hard filter."""
    owned = {item.id: item for item in wardrobe}
    returned = [item for outfit in result.recommendations for item in outfit.items]
    ownership = sum(item.id in owned and item == owned[item.id] for item in returned)
    constraints = sum(
        context.season in item.seasons
        and context.occasion in item.occasions
        and context.formality_min <= item.formality_level <= context.formality_max
        for item in returned
    )
    structures = {"separates": ["top", "bottom", "footwear"], "dress": ["dress", "footwear"]}
    valid_structure = sum(
        [item.category for item in outfit.items] == structures.get(outfit.outfit_type)
        and len({item.id for item in outfit.items}) == len(outfit.items)
        for outfit in result.recommendations
    )
    return {
        "ownership_validity": rate(ownership, len(returned)),
        "hard_constraint_validity": rate(constraints, len(returned)),
        "outfit_structure_validity": rate(valid_structure, len(result.recommendations)),
    }


def outfit_keys(result: RecommendationResponse, records: dict) -> list[list[str]]:
    by_id = {item.id: slug for slug, item in records.items()}
    return [[by_id.get(item.id, f"unknown_id_{item.id}") for item in outfit.items]
            for outfit in result.recommendations]


def check_expectation(expectation: dict, result, baseline, records) -> bool:
    kind = expectation["kind"]
    keys = outfit_keys(result, records)
    present = {slug for outfit in keys for slug in outfit}
    if kind == "nonempty":
        return bool(keys)
    if kind == "empty":
        return not keys and result.candidate_count == 0
    if kind == "contains":
        return expectation["item"] in present
    if kind == "excludes":
        return expectation["item"] not in present
    if kind in {"candidate_count", "eligible_count"}:
        field = "candidate_count" if kind == "candidate_count" else "eligible_item_count"
        return getattr(result, field) == expectation["value"]
    if kind == "exact_order":
        return keys == expectation["outfits"]
    if kind == "all_scores":
        return bool(keys) and all(o.score == expectation["value"] for o in result.recommendations)
    if kind == "preference_change":
        winner, loser = expectation["winner"], expectation["loser"]
        baseline_keys = outfit_keys(baseline, records)
        if (winner not in keys or loser not in keys or winner not in baseline_keys
                or loser not in baseline_keys or not baseline_keys):
            return False
        # Check actual reversal of relative ordering, strict score separation, and
        # the hand-authored expected delta, not just the presence of a bonus.
        affected = winner if expectation["component"] == "preferred_colors" else loser
        after = result.recommendations[keys.index(affected)]
        before = baseline.recommendations[baseline_keys.index(affected)]
        return (
            baseline_keys[0] == expectation["baseline_first"]
            and baseline_keys.index(loser) < baseline_keys.index(winner)
            and keys.index(winner) < keys.index(loser)
            and result.recommendations[keys.index(winner)].score
            > result.recommendations[keys.index(loser)].score
            and getattr(after.score_breakdown, expectation["component"]) == expectation["delta"]
            and after.score - before.score == expectation["delta"]
        )
    raise ValueError(f"Unsupported expectation: {kind}")


def evaluate(data: Dataset) -> dict:
    scenarios = []
    for case in data.scenarios:
        records = build_wardrobe(data, case)
        wardrobe = list(records.values())
        result = rank_outfits(wardrobe, case.context, case.profile)
        baseline = rank_outfits(wardrobe, case.context)
        repeated = rank_outfits(wardrobe, case.context, case.profile)
        permuted = rank_outfits(list(reversed(wardrobe)), case.context, case.profile)
        metrics = measure_output(wardrobe, case.context, result)
        checks = [{"expectation": exp, "passed": check_expectation(exp, result, baseline, records)}
                  for exp in case.expectations]
        deterministic = result == repeated == permuted
        valid = all(value["passed"] == value["total"] for value in metrics.values())
        keys = outfit_keys(result, records)
        scenarios.append({
            "id": case.slug, "name": case.name, "context": case.context.model_dump(mode="json"),
            "candidate_count": result.candidate_count, "eligible_item_count": result.eligible_item_count,
            "returned_outfit_count": len(result.recommendations),
            "top_recommendation": keys[0] if keys else None,
            "top_score": result.recommendations[0].score if keys else None,
            "ordered_outfits": [
                {"items": key, "outfit_type": outfit.outfit_type, "score": outfit.score,
                 "score_breakdown": outfit.score_breakdown.model_dump()}
                for key, outfit in zip(keys, result.recommendations)
            ],
            "baseline_order": outfit_keys(baseline, records),
            "expectations": checks, "metrics": metrics, "deterministic": deterministic,
            "passed": valid and deterministic and all(check["passed"] for check in checks),
        })
    metrics = {}
    for key in scenarios[0]["metrics"]:
        metrics[key] = rate(sum(row["metrics"][key]["passed"] for row in scenarios),
                            sum(row["metrics"][key]["total"] for row in scenarios))
    checks = [check for row in scenarios for check in row["expectations"]]
    metrics["scenario_expectations"] = rate(sum(c["passed"] for c in checks), len(checks))
    for metric, kind in [("preference_sensitivity", "preference_change"), ("no_result_correctness", "empty")]:
        selected = [c for c in checks if c["expectation"]["kind"] == kind]
        metrics[metric] = rate(sum(c["passed"] for c in selected), len(selected))
    metrics["determinism"] = rate(sum(row["deterministic"] for row in scenarios), len(scenarios))
    return {
        "evaluation_version": data.version, "dataset_item_count": len(data.items),
        "scenario_count": len(scenarios), "scenarios": scenarios, "metrics": metrics,
        "passed": all(row["passed"] for row in scenarios),
        "live_ai_evaluation": "Not run; offline deterministic evaluation only.",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-output", type=Path, help="Write a NEW result file (never overwrite).")
    args = parser.parse_args(argv)
    report = evaluate(load_dataset())
    print(f"Task H evaluation v{report['evaluation_version']}: "
          f"{report['dataset_item_count']} items, {report['scenario_count']} scenarios")
    for row in report["scenarios"]:
        top = ", ".join(row["top_recommendation"] or []) or "(none)"
        print(f"{row['id']} {row['name']}: {'PASS' if row['passed'] else 'FAIL'}; "
              f"candidates={row['candidate_count']}; top={top}; score={row['top_score']}")
        for check in row["expectations"]:
            if not check["passed"]:
                print(f"  FAILED: {json.dumps(check['expectation'])}")
    for name, value in report["metrics"].items():
        percentage = "N/A" if value["percent"] is None else f"{value['percent']:g}%"
        print(f"{name}: {value['passed']}/{value['total']} ({percentage})")
    print(report["live_ai_evaluation"])
    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        with args.json_output.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2, ensure_ascii=False)
            output.write("\n")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
