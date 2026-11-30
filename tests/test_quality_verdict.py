from copy import deepcopy

import pytest
from lesson_judge.quality_verdict.service import execute, inspect, schema
from lesson_judge.quality_verdict.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "workshop_rollup": {
        "bread": {"delta": 0.29019026, "coverage": 1, "queries": 1},
        "pastry": {"delta": 0.36907025, "coverage": 1, "queries": 1},
    },
    "aggregate_gain": 0.32963026,
    "unscored": 1,
    "minimum_coverage": 1,
    "minimum_gain": 0.05,
    "max_slice_loss": 0.04,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_quality_verdict_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "decision") == "APPROVE_SEARCH_RELEASE"
    assert value_at(payload, "coverage_blocks") == []
    assert value_at(payload, "unscored") == 1


def test_high_global_gain_does_not_waive_sparse_workshop_coverage(inputs):
    amendment = {"minimum_coverage": 2}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "decision") == "BLOCK_SEARCH_RELEASE"
    assert value_at(payload, "coverage_blocks") == ["bread", "pastry"]


def test_release_policy_change_is_checked_on_the_same_metrics(inputs):
    amendment = {"minimum_gain": 0.9}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "decision") == "BLOCK_SEARCH_RELEASE"
    assert value_at(payload, "reasons") == ["MACRO_GAIN_UNMET"]


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "quality_verdict"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["workshop_rollup"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "workshop_rollup"
    assert "workshop_rollup" in schema()["required"]


def test_stage_observations_are_present_and_stable(inputs):
    stage_record = inspect(inputs)
    assert stage_record["observations"]
    assert stage_record["observations"] == inspect(inputs)["observations"]


def test_stage_never_mutates_the_request(inputs):
    pristine = deepcopy(inputs)
    first = execute(inputs)
    second = execute(inputs)
    assert inputs == pristine
    assert first == second
    assert first is not second
