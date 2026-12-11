"""查询固定接口版本的执行配置。"""
import hashlib
import json
from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum
from src.apps.auto_api.formatters import api_info_configuration
from src.apps.auto_api.selectors.info_version import ApiInfoVersionSelector


def fixed_interface_contract(api_info_id, release_id):
    version = ApiInfoVersionSelector.versions().filter(pk=release_id, api_info_id=api_info_id).exclude(
        status=ApiInfoVersionStatusEnum.DRAFT.value).first()
    if version is None:
        return None
    config = api_info_configuration(version)
    canonical = json.dumps(config, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return {'checksum': hashlib.sha256(canonical.encode()).hexdigest(), 'config': config}
