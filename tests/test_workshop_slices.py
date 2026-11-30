from copy import deepcopy

import pytest
from lesson_judge.workshop_slices.service import execute, inspect, schema
from lesson_judge.workshop_slices.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "query_scores": {
        "crumb": {
            "baseline": {"ndcg": 0.70980974, "judged": 2, "returned": 2},
            "candidate": {"ndcg": 1.0, "judged": 2, "returned": 2},
        },
        "salt": {
            "baseline": {"ndcg": None, "judged": 0, "returned": 0},
            "candidate": {"ndcg": None, "judged": 0, "returned": 0},
        },
        "sugar": {
            "baseline": {"ndcg": 0.63092975, "judged": 1, "returned": 2},
            "candidate": {"ndcg": 1.0, "judged": 1, "returned": 2},
        },
    },
    "query_slices": {"crumb": "bread", "sugar": "pastry", "salt": "bread"},
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_workshop_slices_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "workshop_rollup.bread.coverage") == 1
    assert value_at(payload, "unscored") == 1


def test_empty_review_never_treats_search_as_perfect(inputs):
    amendment = {"query_scores": {}}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "aggregate_gain") == None
    assert value_at(payload, "workshop_rollup") == {}


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "workshop_slices"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["query_scores"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "query_scores"
    assert "query_scores" in schema()["required"]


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
