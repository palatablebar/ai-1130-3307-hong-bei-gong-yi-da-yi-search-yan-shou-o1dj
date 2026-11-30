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
    "query_slices": {"crumb": "bread", "sugar": "pastry", "salt": "bread"},
    "pending_reviews": [],
    "review_quota": 0,
}

PENDING_REVIEWS = [
    {"q": "sugar", "doc": "D", "lanes": ["candidate"]},
    {"q": "sugar", "doc": "X", "lanes": ["baseline"]},
]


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


def test_pending_judgment_that_can_overturn_holds_the_release_ticket(inputs):
    inputs.update({"pending_reviews": PENDING_REVIEWS, "review_quota": 1})
    payload = execute(inputs)
    assert value_at(payload, "decision") == "APPROVE_SEARCH_RELEASE"
    assert value_at(payload, "release_hold") is True
    assert value_at(payload, "pending_review_pairs") == 2
    assert value_at(payload, "decision_critical_pairs") == 1
    assert value_at(payload, "handoff.authorizing_ticket") == "暂缓放行等待补评结果"


def test_limited_quota_is_reserved_for_decision_critical_reviews(inputs):
    inputs.update({"pending_reviews": PENDING_REVIEWS, "review_quota": 1})
    payload = execute(inputs)
    assert value_at(payload, "handoff.review_dispatches") == [
        {"q": "sugar", "doc": "X", "lanes": ["baseline"], "decision_critical": True}
    ]
    assert value_at(payload, "handoff.unassigned_review_pairs") == 1


def test_generous_quota_dispatches_every_pending_pair_critical_first(inputs):
    inputs.update({"pending_reviews": PENDING_REVIEWS, "review_quota": 5})
    payload = execute(inputs)
    orders = value_at(payload, "handoff.review_dispatches")
    assert [row["doc"] for row in orders] == ["X", "D"]
    assert [row["decision_critical"] for row in orders] == [True, False]
    assert value_at(payload, "handoff.unassigned_review_pairs") == 0
    assert value_at(payload, "release_hold") is True


def test_zero_quota_dispatches_nothing_but_still_holds(inputs):
    inputs.update({"pending_reviews": PENDING_REVIEWS, "review_quota": 0})
    payload = execute(inputs)
    assert value_at(payload, "handoff.review_dispatches") == []
    assert value_at(payload, "handoff.unassigned_review_pairs") == 2
    assert value_at(payload, "release_hold") is True


def test_same_question_answer_pair_is_dispatched_only_once(inputs):
    shared = [
        {"q": "sugar", "doc": "X", "lanes": ["baseline"]},
        {"q": "sugar", "doc": "X", "lanes": ["candidate"]},
    ]
    inputs.update({"pending_reviews": shared, "review_quota": 3})
    payload = execute(inputs)
    assert value_at(payload, "pending_review_pairs") == 1
    assert value_at(payload, "handoff.review_dispatches") == [
        {
            "q": "sugar",
            "doc": "X",
            "lanes": ["baseline", "candidate"],
            "decision_critical": True,
        }
    ]


def test_blocked_release_is_not_held_and_keeps_the_current_index(inputs):
    amendment = {"minimum_gain": 0.9}
    inputs.update(amendment)
    inputs.update({"pending_reviews": PENDING_REVIEWS, "review_quota": 1})
    payload = execute(inputs)
    assert value_at(payload, "decision") == "BLOCK_SEARCH_RELEASE"
    assert value_at(payload, "release_hold") is False
    assert value_at(payload, "handoff.authorizing_ticket") == "维持当前工艺文档索引"


def test_negative_review_quota_is_rejected(inputs):
    inputs.update({"review_quota": -1})
    with pytest.raises(StageInputError):
        inspect(inputs)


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
