import json
from pathlib import Path
import subprocess
import sys

import pytest

from app.schemas.ai_recommendation import AIRecommendationRequest, AIRequestInterpretation
from app.schemas.clothing_item import ClothingItemRead
from scripts.evaluate_recommender import (
    BACKEND, DATASET, build_wardrobe, evaluate, load_dataset, main, measure_output,
)
from app.services.recommendations import rank_outfits


def test_fixture_matches_current_schemas_and_references():
    data = load_dataset()
    records = build_wardrobe(data)
    assert len(records) == len(data.items) == 19
    assert len({item.id for item in records.values()}) == 19
    assert len({row["slug"] for row in data.items}) == 19
    assert all(isinstance(item, ClothingItemRead) for item in records.values())
    assert {case.slug for case in data.scenarios} == set("ABCDEFGHIJ")
    for case in data.scenarios:
        assert build_wardrobe(data, case)


@pytest.mark.parametrize("corruption", [
    "duplicate_id", "duplicate_slug", "invalid_enum", "invalid_context",
    "unknown_item", "unknown_expected_item", "unknown_override", "id_override",
    "invalid_override", "duplicate_scenario", "unknown_expectation", "extra_expectation",
])
def test_bad_fixture_is_rejected(tmp_path, corruption):
    raw = json.loads(DATASET.read_text(encoding="utf-8"))
    first, second = raw["items"][:2]
    case = raw["scenarios"][0]
    if corruption == "duplicate_id":
        second["id"] = first["id"]
    elif corruption == "duplicate_slug":
        second["slug"] = first["slug"]
    elif corruption == "invalid_enum":
        first["category"] = "hat"
    elif corruption == "invalid_context":
        case["context"]["formality_min"] = 5
    elif corruption == "unknown_item":
        case["wardrobe"] = ["unknown"]
    elif corruption == "unknown_expected_item":
        case["expectations"] = [{"kind": "contains", "item": "unknown"}]
    elif corruption == "unknown_override":
        case["overrides"] = {"unknown": {"primary_color": "white"}}
    elif corruption == "id_override":
        case["overrides"] = {"white_oxford": {"id": 100}}
    elif corruption == "invalid_override":
        case["overrides"] = {"white_oxford": {"occasions": []}}
    elif corruption == "duplicate_scenario":
        raw["scenarios"][1]["slug"] = case["slug"]
    elif corruption == "unknown_expectation":
        case["expectations"] = [{"kind": "typo"}]
    else:
        case["expectations"][0]["ignored_typo"] = True
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError):
        load_dataset(path)


def test_full_report_is_repeatable_and_offline(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Evaluation must not open a database or network connection.")
    monkeypatch.setattr("socket.socket.connect", forbidden)
    monkeypatch.setattr("sqlalchemy.engine.Engine.connect", forbidden)
    data = load_dataset()
    first = evaluate(data)
    assert first == evaluate(data)
    assert first["passed"]
    assert all(metric["passed"] == metric["total"] for metric in first["metrics"].values())
    assert first["metrics"]["scenario_expectations"]["total"] == 20
    assert first["metrics"]["preference_sensitivity"]["total"] == 3
    assert first["metrics"]["no_result_correctness"]["total"] == 1


@pytest.mark.parametrize("scenario_id", ["F", "G", "H", "I", "J"])
def test_controlled_no_result_preferences_and_tie(scenario_id):
    report = evaluate(load_dataset())
    case = next(row for row in report["scenarios"] if row["id"] == scenario_id)
    assert case["passed"]
    assert all(check["passed"] for check in case["expectations"])
    if scenario_id == "F":
        assert case["top_recommendation"] is None
        assert case["metrics"]["ownership_validity"]["percent"] is None
    if scenario_id in {"G", "H", "I"}:
        assert case["top_recommendation"] != case["baseline_order"][0]


def exercise_result():
    data = load_dataset()
    case = next(case for case in data.scenarios if case.slug == "D")
    records = list(build_wardrobe(data, case).values())
    return records, case.context, rank_outfits(records, case.context)


@pytest.mark.parametrize("changed_field,invalid_value", [
    ("seasons", ["winter"]), ("occasions", ["interview"]), ("formality_level", 5),
])
def test_hard_constraints_detect_synthetic_violations(changed_field, invalid_value):
    records, context, result = exercise_result()
    bad = result.model_copy(deep=True)
    setattr(bad.recommendations[0].items[0], changed_field, invalid_value)
    metric = measure_output(records, context, bad)["hard_constraint_validity"]
    assert metric["passed"] == 2
    assert metric["total"] == 3


@pytest.mark.parametrize("corruption", ["missing", "duplicate", "wrong_category", "wrong_order"])
def test_structure_metric_rejects_invalid_output(corruption):
    records, context, result = exercise_result()
    bad = result.model_copy(deep=True)
    items = bad.recommendations[0].items
    if corruption == "missing":
        items.pop()
    elif corruption == "duplicate":
        items.append(items[0])
    elif corruption == "wrong_category":
        items[0].category = "outerwear"
    else:
        items.reverse()
    assert measure_output(records, context, bad)["outfit_structure_validity"]["passed"] == 0


@pytest.mark.parametrize("field,value", [("id", 9999), ("name", "Forged owned item")])
def test_ownership_checks_identity_and_record_content(field, value):
    records, context, result = exercise_result()
    bad = result.model_copy(deep=True)
    setattr(bad.recommendations[0].items[0], field, value)
    assert measure_output(records, context, bad)["ownership_validity"]["passed"] == 2


def test_failed_expectation_is_reported_and_cli_exits_nonzero(monkeypatch, capsys):
    data = load_dataset()
    data.scenarios[0].expectations = [{"kind": "candidate_count", "value": 999}]
    monkeypatch.setattr("scripts.evaluate_recommender.load_dataset", lambda: data)
    assert main([]) == 1
    assert "FAILED" in capsys.readouterr().out


def test_json_report_cli_works_from_different_directory_and_does_not_overwrite(tmp_path):
    output = tmp_path / "result.json"
    command = [sys.executable, str(BACKEND / "scripts/evaluate_recommender.py"),
               "--json-output", str(output)]
    first = subprocess.run(command, cwd=tmp_path, text=True, capture_output=True)
    assert first.returncode == 0, first.stderr
    saved = output.read_bytes()
    report = json.loads(saved)
    assert report["passed"]
    assert str(BACKEND) not in saved.decode()
    second = subprocess.run(command, cwd=tmp_path, text=True, capture_output=True)
    assert second.returncode != 0
    assert output.read_bytes() == saved


def test_ai_specification_is_schema_valid_but_not_live_accuracy():
    spec = json.loads((BACKEND / "evaluation/ai_interpretation_cases.json").read_text("utf-8"))
    assert len(spec["cases"]) == len({case["slug"] for case in spec["cases"]}) == 4
    assert "not run" in spec["status"]
    for case in spec["cases"]:
        AIRecommendationRequest(prompt=case["prompt"], season="fall")
        for minimum, maximum in case["acceptable_ranges"]:
            AIRequestInterpretation(occasion=case["occasion"], formality_min=minimum,
                                    formality_max=maximum, summary="Controlled expected context.")
