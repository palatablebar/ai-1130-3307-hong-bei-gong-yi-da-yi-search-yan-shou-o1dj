from copy import deepcopy

import pytest
from lesson_judge.graded_metrics.service import execute, inspect, schema
from lesson_judge.graded_metrics.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "frozen_grades": {"crumb": {"A": 3, "B": 1}, "salt": {"G": 0}, "sugar": {"C": 2}},
    "aligned_runs": {
        "baseline": {
            "crumb": {"ranking": ["B", "A"], "dupes": 0},
            "salt": {"ranking": [], "dupes": 0},
            "sugar": {"ranking": ["X", "C"], "dupes": 0},
        },
        "candidate": {
            "crumb": {"ranking": ["A", "B"], "dupes": 1},
            "salt": {"ranking": [], "dupes": 0},
            "sugar": {"ranking": ["C", "D"], "dupes": 0},
        },
    },
    "rank_cutoff": 2,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_graded_metrics_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "query_scores.crumb.candidate.ndcg") == 1.0
    assert value_at(payload, "query_scores.salt.candidate.ndcg") == None


def test_zero_positive_query_is_excluded_from_the_gain_average(inputs):
    amendment = {"frozen_grades": {"salt": {"G": 0}}}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "query_scores.salt.baseline.ndcg") == None


def test_unjudged_pairs_are_listed_once_per_question_answer(inputs):
    payload = execute(inputs)
    assert value_at(payload, "pending_reviews") == [
        {"q": "sugar", "doc": "D", "lanes": ["candidate"]},
        {"q": "sugar", "doc": "X", "lanes": ["baseline"]},
    ]


def test_same_answer_in_both_rankings_shares_one_pending_review(inputs):
    inputs["aligned_runs"]["candidate"]["sugar"] = {"ranking": ["X", "C"], "dupes": 0}
    payload = execute(inputs)
    assert value_at(payload, "pending_reviews") == [
        {"q": "sugar", "doc": "X", "lanes": ["baseline", "candidate"]}
    ]


def test_judged_documents_never_enter_the_pending_review_list(inputs):
    inputs["frozen_grades"]["sugar"]["X"] = 1
    inputs["frozen_grades"]["sugar"]["D"] = 3
    payload = execute(inputs)
    assert value_at(payload, "pending_reviews") == []


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "graded_metrics"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["frozen_grades"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "frozen_grades"
    assert "frozen_grades" in schema()["required"]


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
