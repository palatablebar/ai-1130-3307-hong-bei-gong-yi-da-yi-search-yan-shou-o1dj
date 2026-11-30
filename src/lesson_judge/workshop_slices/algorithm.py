from .contracts import WorkshopSlices
from collections import defaultdict
from statistics import mean


def calculate(request: WorkshopSlices) -> dict:
    query_scores = request.query_scores
    query_slices = request.query_slices
    buckets = defaultdict(list)
    zero = 0
    for q, scores in query_scores.items():
        before = scores["baseline"]["ndcg"]
        after = scores["candidate"]["ndcg"]
        if before is None or after is None:
            zero += 1
            continue
        buckets[query_slices[q]].append((after - before, after > 0))
    evidence = {
        name: {
            "delta": round(mean(p[0] for p in items), 8),
            "coverage": sum(p[1] for p in items),
            "queries": len(items),
        }
        for name, items in sorted(buckets.items())
    }
    all_pairs = [item for subset in buckets.values() for item in subset]
    return {
        "workshop_rollup": evidence,
        "aggregate_gain": round(mean(p[0] for p in all_pairs), 8) if all_pairs else None,
        "unscored": zero,
    }


def review(request: WorkshopSlices, output: dict) -> dict:
    if not (
        sum(row["queries"] for row in output["workshop_rollup"].values()) + output["unscored"]
        == len(request.query_scores)
    ):
        raise ValueError("workshop_slices" + " 结果无法与业务输入对账")
    result = {
        "workshop_groups": len(output["workshop_rollup"]),
        "eligible_workshop_queries": sum(
            row["queries"] for row in output["workshop_rollup"].values()
        ),
        "failed_to_score": output["unscored"],
    }
    return result
