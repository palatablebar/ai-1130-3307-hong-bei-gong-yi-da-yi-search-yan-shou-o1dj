from .contracts import QualityVerdict


def handoff(request: QualityVerdict, outcome: dict) -> dict:
    """形成教研验收队列，保留缺覆盖和倒排退化两个可并行处理的整改工单。"""
    review_queue = []
    for class_group, evidence in outcome["slice_coverage"].items():
        steps = []
        if class_group in outcome["coverage_blocks"]:
            steps.append("补充命中可用工艺说明的查询")
        if class_group in outcome["regressions"]:
            steps.append("核查首屏工艺术语的候选顺序")
        review_queue.append(
            {
                "workshop": class_group,
                "evaluated_queries": evidence["queries"],
                "measured_gain": evidence["delta"],
                "next_actions": steps,
            }
        )
    verified_groups = sum(not row["next_actions"] for row in review_queue)
    release_ticket = (
        "允许教室检索新版本"
        if outcome["decision"] == "APPROVE_SEARCH_RELEASE"
        else "维持当前工艺文档索引"
    )
    return {
        "verified_workshop_groups": verified_groups,
        "actions_by_workshop": review_queue,
        "authorizing_ticket": release_ticket,
        "unjudged_queries": outcome["unscored"],
    }
