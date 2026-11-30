from .contracts import SearchRuns


def calculate(request: SearchRuns) -> dict:
    frozen_grades = request.frozen_grades
    reference = request.reference
    challenger = request.challenger
    top_k = request.top_k
    if not 1 <= top_k <= 100:
        raise ValueError("invalid rank cutoff")
    runs = {}
    for label, collection in [("baseline", reference), ("candidate", challenger)]:
        shaped = {}
        for q in sorted(frozen_grades):
            received = collection.get(q, [])
            if not isinstance(received, list) or any(
                not isinstance(doc, str) or not doc for doc in received
            ):
                raise ValueError("invalid ranking document key")
            sequence = list(dict.fromkeys(received))
            shaped[q] = {"ranking": sequence[:top_k], "dupes": len(received) - len(sequence)}
        runs[label] = shaped
    return {"aligned_runs": runs, "rank_cutoff": top_k}


def review(request: SearchRuns, output: dict) -> dict:
    if not (
        all(
            len(row["ranking"]) <= request.top_k
            for lane in output["aligned_runs"].values()
            for row in lane.values()
        )
    ):
        raise ValueError("search_runs" + " 结果无法与业务输入对账")
    result = {
        "deduped_teacher_documents": sum(
            row["dupes"] for row in output["aligned_runs"]["candidate"].values()
        ),
        "candidate_ranked_queries": sum(
            bool(row["ranking"]) for row in output["aligned_runs"]["candidate"].values()
        ),
        "baseline_ranked_queries": sum(
            bool(row["ranking"]) for row in output["aligned_runs"]["baseline"].values()
        ),
    }
    return result
