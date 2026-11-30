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


POLICY = "按切片覆盖、允许退化和全局改进逐层裁决，保留所有阻断原因；待补判分可能推翻放行时暂缓发布单，补评名额优先派给能左右放行的答疑。"
STAGE = "quality_verdict"


class PendingReviewRow(TypedDict):
    q: StrictStr
    doc: StrictStr
    lanes: list[StrictStr]


class QualityVerdict(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    workshop_rollup: dict[str, JsonValue]
    aggregate_gain: JsonValue
    unscored: StrictInt
    minimum_coverage: StrictInt
    minimum_gain: float
    max_slice_loss: float
    frozen_grades: dict[str, JsonValue]
    aligned_runs: dict[str, JsonValue]
    rank_cutoff: StrictInt
    query_slices: dict[str, JsonValue]
    pending_reviews: list[PendingReviewRow]
    review_quota: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if not -1 <= self.minimum_gain <= 1:
            raise ValueError("总体增益超出NDCG可表示范围")
        if not 0 <= self.max_slice_loss <= 1:
            raise ValueError("评测切片退化限制无效")
        if self.review_quota < 0:
            raise ValueError("补评名额不能为负")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> QualityVerdict:
    try:
        return QualityVerdict.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = QualityVerdict.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
