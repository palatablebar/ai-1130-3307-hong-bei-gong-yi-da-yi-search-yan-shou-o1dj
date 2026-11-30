from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import NotRequired, TypedDict


POLICY = "计算分级 NDCG 与标注覆盖，无正例查询单计而不计入均值；同题同答的未判分文档共用一条待补记录。"
STAGE = "graded_metrics"


class GradedMetrics(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    frozen_grades: dict[str, JsonValue]
    aligned_runs: dict[str, JsonValue]
    rank_cutoff: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if not 1 <= self.rank_cutoff <= 100:
            raise ValueError("评测深度超出首屏支持范围")
        if set(self.aligned_runs) != {"baseline", "candidate"}:
            raise ValueError("评测报告需要两个对照赛道")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> GradedMetrics:
    try:
        return GradedMetrics.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = GradedMetrics.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
