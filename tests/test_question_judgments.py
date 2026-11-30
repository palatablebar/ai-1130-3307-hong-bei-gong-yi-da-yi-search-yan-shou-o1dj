from copy import deepcopy

import pytest
from lesson_judge.question_judgments.service import execute, inspect, schema
from lesson_judge.question_judgments.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "judgments": [
        {"q": "crumb", "doc": "A", "grade": 3, "at": 1, "slice": "bread"},
        {"q": "crumb", "doc": "B", "grade": 1, "at": 2, "slice": "bread"},
        {"q": "sugar", "doc": "C", "grade": 2, "at": 2, "slice": "pastry"},
        {"q": "sugar", "doc": "D", "grade": 3, "at": 20, "slice": "pastry"},
        {"q": "salt", "doc": "G", "grade": 0, "at": 2, "slice": "bread"},
    ],
    "freeze": 12,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_question_judgments_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "frozen_grades.sugar") == {"C": 2}
    assert value_at(payload, "query_slices.crumb") == "bread"


def test_future_relevance_judgments_do_not_regrade_benchmark(inputs):
    amendment = {"freeze": 1}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "frozen_grades") == {"crumb": {"A": 3}}


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "question_judgments"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["judgments"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "judgments"
    assert "judgments" in schema()["required"]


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
