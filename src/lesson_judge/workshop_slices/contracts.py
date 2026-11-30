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


POLICY = "按查询等权汇总各教研组差分。没有正例的组继续记录但不作为零分。"
STAGE = "workshop_slices"


class WorkshopSlices(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    query_scores: dict[str, JsonValue]
    query_slices: dict[str, JsonValue]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if self.query_scores.keys() - self.query_slices.keys():
            raise ValueError("每个工艺查询须归入教研切片")
        if any(not area for area in self.query_slices.values()):
            raise ValueError("评测切片不得为空")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> WorkshopSlices:
    try:
        return WorkshopSlices.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = WorkshopSlices.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
