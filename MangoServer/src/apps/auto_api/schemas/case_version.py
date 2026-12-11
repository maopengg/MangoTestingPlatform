from typing import Literal

from src.common.schemas import StrictSchema


class ApiCaseVersionSelection(StrictSchema):
    case_id: int
    release_id: int
    version_no: int | None = None
    execution_source: Literal['editing', 'prepublished', 'published']


CASE_VERSION_CONFIG_FIELDS = (
    'case_flow', 'parametrize', 'front_custom', 'front_sql', 'front_headers',
    'front_public', 'front_auth_config', 'resource_cleanup', 'callback_checks', 'posterior_sql',
)
