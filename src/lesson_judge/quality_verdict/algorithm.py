from ..graded_metrics.algorithm import calculate as score_queries
from ..graded_metrics.contracts import GradedMetrics
from ..workshop_slices.algorithm import calculate as roll_up_slices
from ..workshop_slices.contracts import WorkshopSlices

from .contracts import QualityVerdict

from .dispatch import handoff

SUPPLEMENTARY_GRADES = (1, 2, 3)


def _decide(workshop_rollup, aggregate_gain, minimum_coverage, minimum_gain, max_slice_loss):
    missing = []
    regressions = []
    for name, metric in sorted(workshop_rollup.items()):
        if metric["coverage"] < minimum_coverage:
            missing.append(name)
        if metric["delta"] < -max_slice_loss:
            regressions.append(name)
    reasons = []
    if aggregate_gain is None or aggregate_gain < minimum_gain:
        reasons.append("MACRO_GAIN_UNMET")
    if missing:
        reasons.append("COVERAGE_SHORTFALL")
    if regressions:
        reasons.append("SLICE_REGRESSION")
    decision = "BLOCK_SEARCH_RELEASE" if reasons else "APPROVE_SEARCH_RELEASE"
    return decision, missing, regressions, reasons


def _decision_with_grade(request: QualityVerdict, query, doc, grade):
    truth = {q: dict(docs) for q, docs in request.frozen_grades.items()}
    truth.setdefault(query, {})[doc] = grade
    scored = score_queries(
        GradedMetrics(
            frozen_grades=truth,
            aligned_runs=request.aligned_runs,
            rank_cutoff=request.rank_cutoff,
        )
    )
    rolled = roll_up_slices(
        WorkshopSlices(query_scores=scored["query_scores"], query_slices=request.query_slices)
    )
    decision, _, _, _ = _decide(
        rolled["workshop_rollup"],
        rolled["aggregate_gain"],
        request.minimum_coverage,
        request.minimum_gain,
        request.max_slice_loss,
    )
    return decision


def _review_plan(request: QualityVerdict, decision):
    merged = {}
    for row in request.pending_reviews:
        lanes = merged.setdefault((row["q"], row["doc"]), set())
        lanes.update(row["lanes"])
    plan = []
    for (query, doc), lanes in sorted(merged.items()):
        critical = any(
            _decision_with_grade(request, query, doc, grade) != decision
            for grade in SUPPLEMENTARY_GRADES
        )
        plan.append(
            {
                "q": query,
                "doc": doc,
                "lanes": sorted(lanes),
                "decision_critical": critical,
            }
        )
    plan.sort(key=lambda row: (not row["decision_critical"], row["q"], row["doc"]))
    return plan


def calculate(request: QualityVerdict) -> dict:
    workshop_rollup = request.workshop_rollup
    aggregate_gain = request.aggregate_gain
    unscored = request.unscored
    minimum_coverage = request.minimum_coverage
    minimum_gain = request.minimum_gain
    max_slice_loss = request.max_slice_loss
    if minimum_coverage < 1 or max_slice_loss < 0:
        raise ValueError("unsupported release thresholds")
    decision, missing, regressions, reasons = _decide(
        workshop_rollup, aggregate_gain, minimum_coverage, minimum_gain, max_slice_loss
    )
    plan = _review_plan(request, decision)
    critical = sum(row["decision_critical"] for row in plan)
    release_hold = decision == "APPROVE_SEARCH_RELEASE" and critical > 0
    dispatches = plan[: request.review_quota]
    outcome = {
        "decision": decision,
        "delta_ndcg": aggregate_gain,
        "slice_coverage": workshop_rollup,
        "coverage_blocks": missing,
        "regressions": regressions,
        "unscored": unscored,
        "reasons": reasons,
        "release_hold": release_hold,
        "pending_review_pairs": len(plan),
        "decision_critical_pairs": critical,
    }
    outcome["handoff"] = handoff(request, outcome, dispatches)
    return outcome


def review(request: QualityVerdict, output: dict) -> dict:
    if not (
        set(output["regressions"] + output["coverage_blocks"]) <= request.workshop_rollup.keys()
    ):
        raise ValueError("quality_verdict" + " 结果无法与业务输入对账")
    orders = output["handoff"]["review_dispatches"]
    pairs = [(row["q"], row["doc"]) for row in orders]
    declared = {(row["q"], row["doc"]) for row in request.pending_reviews}
    if (
        len(pairs) != len(set(pairs))
        or not set(pairs) <= declared
        or len(orders) > request.review_quota
    ):
        raise ValueError("quality_verdict" + " 结果无法与业务输入对账")
    result = {
        "coverage_failure_groups": len(output["coverage_blocks"]),
        "material_regression_groups": len(output["regressions"]),
        "searchable_release": output["decision"] == "APPROVE_SEARCH_RELEASE",
        "release_hold": output["release_hold"],
        "pending_review_pairs": output["pending_review_pairs"],
        "decision_critical_pairs": output["decision_critical_pairs"],
        "dispatched_review_orders": len(orders),
        "unassigned_review_pairs": output["handoff"]["unassigned_review_pairs"],
    }
    return result
