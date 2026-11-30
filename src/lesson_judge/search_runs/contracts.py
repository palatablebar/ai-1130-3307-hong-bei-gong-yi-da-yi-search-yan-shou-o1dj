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


POLICY = "首屏按文档身份去重，记录每条查询的重复损耗和可对照排名。"
STAGE = "search_runs"


class SearchRuns(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    frozen_grades: dict[str, JsonValue]
    reference: dict[str, JsonValue]
    challenger: dict[str, JsonValue]
    top_k: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(not isinstance(rows, list) for rows in self.reference.values()):
            raise ValueError("基准赛道须按查询提交文档序列")
        if any(not isinstance(rows, list) for rows in self.challenger.values()):
            raise ValueError("候选赛道须按查询提交文档序列")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> SearchRuns:
    try:
        return SearchRuns.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = SearchRuns.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
