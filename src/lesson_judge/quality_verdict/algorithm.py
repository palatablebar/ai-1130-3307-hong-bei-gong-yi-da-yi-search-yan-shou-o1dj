from .contracts import QualityVerdict

from .dispatch import handoff


def calculate(request: QualityVerdict) -> dict:
    workshop_rollup = request.workshop_rollup
    aggregate_gain = request.aggregate_gain
    unscored = request.unscored
    minimum_coverage = request.minimum_coverage
    minimum_gain = request.minimum_gain
    max_slice_loss = request.max_slice_loss
    if minimum_coverage < 1 or max_slice_loss < 0:
        raise ValueError("unsupported release thresholds")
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
    outcome = {
        "decision": "BLOCK_SEARCH_RELEASE" if reasons else "APPROVE_SEARCH_RELEASE",
        "delta_ndcg": aggregate_gain,
        "slice_coverage": workshop_rollup,
        "coverage_blocks": missing,
        "regressions": regressions,
        "unscored": unscored,
        "reasons": reasons,
    }
    outcome["handoff"] = handoff(request, outcome)
    return outcome


def review(request: QualityVerdict, output: dict) -> dict:
    if not (
        set(output["regressions"] + output["coverage_blocks"]) <= request.workshop_rollup.keys()
    ):
        raise ValueError("quality_verdict" + " 结果无法与业务输入对账")
    result = {
        "coverage_failure_groups": len(output["coverage_blocks"]),
        "material_regression_groups": len(output["regressions"]),
        "searchable_release": output["decision"] == "APPROVE_SEARCH_RELEASE",
    }
    return result
