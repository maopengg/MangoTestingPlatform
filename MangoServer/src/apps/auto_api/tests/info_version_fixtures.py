"""关系化接口版本测试夹具，只在调用者配置的隔离数据库中使用。"""
from copy import deepcopy
from src.apps.auto_api.models import ApiInfoRelease, ApiInfoHttpConfig


def http_version(api_info, *, configuration=None, status=None, version_no=None):
    config = configuration or {}
    if status is None:
        status = 'frozen' if version_no is None else 'deprecated'
    version = ApiInfoRelease.objects.create(api_info=api_info, url=config.get('url', '/example'),
        protocol_type=config.get('protocol_type', 'http'), status=status, version_no=version_no,
        posterior_json_path=deepcopy(config.get('posterior_json_path', [])),
        posterior_re=deepcopy(config.get('posterior_re', [])), posterior_func=config.get('posterior_func'))
    ApiInfoHttpConfig.objects.create(release=version, method=config.get('method', 0),
        headers=deepcopy(config.get('headers')), params=config.get('params'),
        body_type=config.get('body_type', 'none'), body_config=deepcopy(config.get('body_config')),
        sse_config=deepcopy(config.get('sse_config')))
    return version
