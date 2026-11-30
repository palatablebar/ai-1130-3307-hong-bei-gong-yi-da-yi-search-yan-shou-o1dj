from copy import deepcopy

import pytest

from lesson_judge.receipt import verify
from lesson_judge.workflow import run

from conftest import value_at


def test_release_ticket_is_held_while_pending_reviews_can_overturn(case):
    report = run(case)
    result = report["result"]
    assert result["decision"] == "APPROVE_SEARCH_RELEASE"
    assert result["release_hold"] is True
    assert result["pending_review_pairs"] == 2
    assert result["decision_critical_pairs"] == 1
    assert result["handoff"]["authorizing_ticket"] == "暂缓放行等待补评结果"


def test_limited_quota_is_reserved_for_decision_critical_reviews(case):
    handoff = run(case)["result"]["handoff"]
    assert handoff["review_quota"] == 1
    assert handoff["review_dispatches"] == [
        {"q": "sugar", "doc": "X", "lanes": ["baseline"], "decision_critical": True}
    ]
    assert handoff["unassigned_review_pairs"] == 1


def test_rerun_never_duplicates_dispatch_orders(case):
    first = run(case)
    second = run(case)
    orders = first["result"]["handoff"]["review_dispatches"]
    assert orders == second["result"]["handoff"]["review_dispatches"]
    assert len({(row["q"], row["doc"]) for row in orders}) == len(orders)
    assert first["receipt_sha256"] == second["receipt_sha256"]


def test_late_supplementary_judgments_do_not_rewrite_the_ticket(case):
    sealed = run(case)
    amended = deepcopy(case)
    amended["judgments"] = case["judgments"] + [
        {"q": "sugar", "doc": "X", "grade": 3, "at": 30, "slice": "pastry"},
        {"q": "sugar", "doc": "D", "grade": 3, "at": 31, "slice": "pastry"},
    ]
    assert run(amended)["result"] == sealed["result"]
    assert verify(sealed, case)["valid"] is True


def test_arrived_supplementary_judgments_can_lift_the_hold(case):
    amended = deepcopy(case)
    amended["judgments"] = case["judgments"] + [
        {"q": "sugar", "doc": "X", "grade": 1, "at": 10, "slice": "pastry"},
        {"q": "sugar", "doc": "D", "grade": 3, "at": 10, "slice": "pastry"},
    ]
    result = run(amended)["result"]
    assert result["decision"] == "APPROVE_SEARCH_RELEASE"
    assert result["release_hold"] is False
    assert result["pending_review_pairs"] == 0
    assert result["handoff"]["authorizing_ticket"] == "允许教室检索新版本"
    assert result["handoff"]["review_dispatches"] == []


def test_blocked_release_keeps_index_and_still_dispatches_within_quota(exception_case):
    result = run(exception_case)["result"]
    assert result["decision"] == "BLOCK_SEARCH_RELEASE"
    assert result["release_hold"] is False
    assert result["handoff"]["authorizing_ticket"] == "维持当前工艺文档索引"
    assert result["handoff"]["review_dispatches"] == [
        {"q": "sugar", "doc": "D", "lanes": ["candidate"], "decision_critical": False}
    ]


def test_same_pair_shared_across_rankings_uses_one_dispatch(case):
    amended = deepcopy(case)
    amended["challenger"]["sugar"] = ["X", "C"]
    amended["review_quota"] = 2
    result = run(amended)["result"]
    orders = result["handoff"]["review_dispatches"]
    assert orders == [
        {
            "q": "sugar",
            "doc": "X",
            "lanes": ["baseline", "candidate"],
            "decision_critical": False,
        }
    ]
    assert result["pending_review_pairs"] == 1
    assert result["release_hold"] is False


def test_review_quota_is_a_required_case_field(client, case):
    del case["review_quota"]
    response = client.post("/api/run", json=case)
    assert response.status_code == 422
    assert response.json()["detail"] == {
        "code": "INVALID_DOCUMENT",
        "stage": None,
        "fields": [{"field": "review_quota", "kind": "missing"}],
    }


def test_negative_review_quota_is_rejected_by_the_verdict_stage(client, case):
    case["review_quota"] = -1
    response = client.post("/api/run", json=case)
    assert response.status_code == 422
    problem = response.json()["detail"]
    assert problem["code"] == "STAGE_INPUT_REJECTED"
    assert problem["stage"] == "quality_verdict"


def test_held_release_receipt_still_verifies(client, case):
    response = client.post("/api/run", json=case)
    assert response.status_code == 200
    recorded = response.json()
    assert value_at(recorded, "result.release_hold") is True
    receipt = {"receipt": recorded, "source": case}
    assert client.post("/api/verify", json=receipt).json()["valid"] is True
