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


POLICY = "金标冻结时点只使用已作出的最新判定，并阻断同版评分矛盾。"
STAGE = "question_judgments"


class JudgmentsRow(TypedDict):
    at: StrictInt
    doc: StrictStr
    grade: StrictInt
    q: StrictStr
    slice: StrictStr


class QuestionJudgments(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    judgments: list[JudgmentsRow]
    freeze: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if self.freeze < 0:
            raise ValueError("工艺标注冻结日不能为负")
        if any(not row["q"] or not row["doc"] for row in self.judgments):
            raise ValueError("缺查询或工艺答案标识")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> QuestionJudgments:
    try:
        return QuestionJudgments.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = QuestionJudgments.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
