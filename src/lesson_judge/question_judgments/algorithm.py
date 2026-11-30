from .contracts import QuestionJudgments
from collections import defaultdict


def calculate(request: QuestionJudgments) -> dict:
    judgments = request.judgments
    freeze = request.freeze
    points = defaultdict(dict)
    slices = {}
    for row in judgments:
        if row["at"] > freeze:
            continue
        query, doc, grade = row["q"], row["doc"], row["grade"]
        if type(grade) is not int or grade not in range(4):
            raise ValueError("invalid relevance grade")
        if slices.setdefault(query, row["slice"]) != row["slice"]:
            raise ValueError("one query cannot belong to several slices")
        levels = points[query].setdefault(doc, {})
        if levels.setdefault(row["at"], grade) != grade:
            raise ValueError("concurrent grades contradict")
    truth = {
        q: {doc: versions[max(versions)] for doc, versions in sorted(info.items())}
        for q, info in sorted(points.items())
    }
    return {"frozen_grades": truth, "query_slices": slices}


def review(request: QuestionJudgments, output: dict) -> dict:
    if not (output["frozen_grades"].keys() == output["query_slices"].keys()):
        raise ValueError("question_judgments" + " 结果无法与业务输入对账")
    result = {
        "available_gold_queries": len(output["frozen_grades"]),
        "judged_document_pairs": sum(len(row) for row in output["frozen_grades"].values()),
        "late_review_cards": sum(row["at"] > request.freeze for row in request.judgments),
    }
    counts_by_grade = [0, 0, 0, 0]
    for label_group in output["frozen_grades"].values():
        for label in label_group.values():
            counts_by_grade[label] += 1
    result["question_pool_grade_histogram"] = counts_by_grade
    result["queries_with_no_helpful_recipe"] = sorted(
        q for q, labels in output["frozen_grades"].items() if not any(labels.values())
    )
    return result
