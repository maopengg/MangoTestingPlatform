from copy import deepcopy
from typing import Any

from pydantic import Field

from src.common.schemas import OpenSchema, StrictSchema


class ApiInfoReleaseRuntimeSnapshotModel(OpenSchema):
    pass


class ApiInfoConfigurationModel(StrictSchema):
    api_info: dict[str, Any] = Field(default_factory=dict)
    runtime: ApiInfoReleaseRuntimeSnapshotModel = Field(default_factory=ApiInfoReleaseRuntimeSnapshotModel)

    @classmethod
    def from_payload(cls, payload: dict[str, Any] | None) -> 'ApiInfoConfigurationModel':
        return cls.model_validate(deepcopy(payload or {}))
