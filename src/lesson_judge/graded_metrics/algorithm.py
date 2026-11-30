from .contracts import GradedMetrics
from math import fsum, log2


def calculate(request: GradedMetrics) -> dict:
    frozen_grades = request.frozen_grades
    aligned_runs = request.aligned_runs
    rank_cutoff = request.rank_cutoff

    def dcg(grades):
        return fsum((2**value - 1) / log2(index + 2) for index, value in enumerate(grades))

    scorecards = {}
    for q, truth in sorted(frozen_grades.items()):
        ideal = dcg(sorted(truth.values(), reverse=True)[:rank_cutoff])
        results = {}
        for lane in ("baseline", "candidate"):
            ranking = aligned_runs[lane][q]["ranking"]
            raw = dcg([truth.get(key, 0) for key in ranking])
            results[lane] = {
                "ndcg": round(raw / ideal, 8) if ideal else None,
                "judged": sum(key in truth for key in ranking),
                "returned": len(ranking),
            }
        scorecards[q] = results
    disagreements = []
    for query, pair in scorecards.items():
        trial = pair["candidate"]
        champion = pair["baseline"]
        if trial["ndcg"] is None or champion["ndcg"] is None:
            continue
        if trial["ndcg"] > champion["ndcg"] and trial["judged"] < champion["judged"]:
            disagreements.append(query)
    pending = {}
    for q in sorted(frozen_grades):
        truth = frozen_grades[q]
        for lane in ("baseline", "candidate"):
            for doc in aligned_runs[lane][q]["ranking"]:
                if doc not in truth:
                    pending.setdefault((q, doc), set()).add(lane)
    pending_reviews = [
        {"q": q, "doc": doc, "lanes": sorted(lanes)}
        for (q, doc), lanes in sorted(pending.items())
    ]
    return {
        "query_scores": scorecards,
        "manual_grade_needed": disagreements,
        "pending_reviews": pending_reviews,
    }


def review(request: GradedMetrics, output: dict) -> dict:
    if not (
        all(
            0 <= lane["ndcg"] <= 1 or False
            for pair in output["query_scores"].values()
            for lane in pair.values()
            if lane["ndcg"] is not None
        )
    ):
        raise ValueError("graded_metrics" + " 结果无法与业务输入对账")
    result = {
        "zero_gain_queries": sum(
            result["candidate"]["ndcg"] is None for result in output["query_scores"].values()
        ),
        "unjudged_candidate_rows": sum(
            result["candidate"]["returned"] - result["candidate"]["judged"]
            for result in output["query_scores"].values()
        ),
        "measured_graded_queries": len(output["query_scores"]),
        "pending_review_pairs": len(output["pending_reviews"]),
        "shared_pending_pairs": sum(
            len(row["lanes"]) > 1 for row in output["pending_reviews"]
        ),
    }
    return result
