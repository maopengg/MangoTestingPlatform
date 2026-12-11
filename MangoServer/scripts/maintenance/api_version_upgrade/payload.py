"""Pure conversion helpers. Business request/response bodies are never recursively rewritten."""
from copy import deepcopy
import hashlib
import json
import gzip


CONFIG_FIELDS = ('case_flow', 'parametrize', 'front_custom', 'front_sql', 'front_headers',
                 'front_public', 'front_auth_config', 'resource_cleanup', 'callback_checks', 'posterior_sql')

def read_result_file(source, limit=256 * 1024 * 1024):
    with source:
        position = source.tell()
        compressed = source.read(2) == b'\x1f\x8b'
        source.seek(position)
        if compressed:
            with gzip.GzipFile(fileobj=source, mode='rb') as decoded:
                value = decoded.read(limit + 1)
        else:
            value = source.read(limit + 1)
    if len(value) > limit:
        raise RuntimeError('结果文件解压后超过 256MiB，保留旧对象并停止迁移')
    return value

def encode_result_file(value):
    return gzip.compress(value, compresslevel=6, mtime=0)


def checksum(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode()).hexdigest()


def positive_id(value):
    if isinstance(value, bool) or not str(value).isascii() or not str(value).isdigit() or int(value) <= 0:
        raise RuntimeError('迁移发现无效身份，拒绝猜测绑定')
    return int(value)


def configuration(source):
    result = {key: deepcopy(source.get(key, None if key == 'case_flow' else [])) for key in CONFIG_FIELDS}
    for key, value in result.items():
        if key != 'case_flow' and not isinstance(value, list):
            raise RuntimeError(f'版本配置字段结构异常：{key}')
    result['front_headers'] = [positive_id(value) for value in result['front_headers']]
    return result


def revision_payload(revision):
    value = deepcopy(revision.payload)
    if revision.snapshot_schema_version != 2 or not isinstance(value, dict) or checksum(value) != revision.checksum:
        raise RuntimeError(f'旧修订格式或校验和异常：revision={revision.pk}')
    if positive_id(value.get('api_case', {}).get('id')) != revision.api_case_id:
        raise RuntimeError(f'旧修订跨 Case 绑定：revision={revision.pk}')
    configuration(value['api_case'])
    if not isinstance(value.get('api_case_detailed'), list):
        raise RuntimeError(f'旧修订缺少步骤树：revision={revision.pk}')
    runtime = value.get('runtime') or {}
    if runtime.get('unsupported_dependency_types') or runtime.get('gray_configs'):
        raise RuntimeError(f'旧修订包含不支持的依赖：revision={revision.pk}')
    step_ids, scene_ids = set(), set()
    for step in value['api_case_detailed']:
        step_id = positive_id(step.get('id'))
        if step_id in step_ids or step.get('logical_id') != f'step-{step_id}':
            raise RuntimeError(f'旧修订步骤身份冲突：revision={revision.pk}')
        step_ids.add(step_id)
        positive_id(step.get('api_info_id'))
        positive_id(step.get('api_info_revision_id'))
        if not isinstance(step.get('api_case_detailed_parameter'), list):
            raise RuntimeError(f'旧修订缺少场景树：revision={revision.pk}')
        for scene in step['api_case_detailed_parameter']:
            scene_id = positive_id(scene.get('id'))
            if scene_id in scene_ids or positive_id(scene.get('case_detailed')) != step_id:
                raise RuntimeError(f'旧修订场景归属冲突：revision={revision.pk}')
            scene_ids.add(scene_id)
            marker = scene.get('is_test_point')
            if (marker is not None and type(marker) is not bool) or scene.get('gray_configs'):
                raise RuntimeError(f'旧修订场景标记或依赖异常：revision={revision.pk}')
            if not isinstance(scene.get('headers', []), list):
                raise RuntimeError(f'旧修订请求头不是 ID 列表：revision={revision.pk}')
            scene['headers'] = [positive_id(value) for value in scene.get('headers', [])]
    return value


def remap_key(key, mapping):
    if not isinstance(key, str) or not key.startswith('step-'):
        raise RuntimeError('回调或清理缺少明确的触发步骤')
    return f'step-{mapped_id(key[5:], mapping)}'


def mapped_id(value, mapping):
    key = str(positive_id(value))
    if key not in mapping:
        raise RuntimeError('执行证据或配置引用了所属版本中不存在的步骤/场景，拒绝跨版本回退')
    return mapping[key]


def remap_configuration(config, step_map):
    result = deepcopy(config)
    for field in ('callback_checks', 'resource_cleanup'):
        for rule in result[field]:
            rule['trigger_step_key'] = remap_key(rule.get('trigger_step_key'), step_map)
            if field == 'resource_cleanup':
                for update in rule.get('version_updates') or []:
                    update['trigger_step_key'] = remap_key(update.get('trigger_step_key'), step_map)
    # case_flow 是旧步骤顺序表达式；只替换明确的 step-ID 标识，不触碰任意业务字符串。
    if result['case_flow']:
        import re
        result['case_flow'] = re.sub(r'\bstep-(\d+)\b',
            lambda match: f'step-{mapped_id(match.group(1), step_map)}', result['case_flow'])
    return result


def validate_configuration_step_references(config, steps):
    owners = {f"step-{step['id']}": step['api_info_id'] for step in steps}
    for field in ('callback_checks', 'resource_cleanup'):
        for rule in config[field]:
            references = [rule]
            if field == 'resource_cleanup':
                references.extend(rule.get('version_updates') or [])
            for reference in references:
                key = reference.get('trigger_step_key')
                if key not in owners or (reference.get('api_info_id') is not None
                                         and owners[key] != reference['api_info_id']):
                    raise RuntimeError('配置步骤引用缺失或接口归属不一致，拒绝跨版本换绑')


def remap_result(value, version_id, step_map, scene_map):
    result = deepcopy(value)
    if isinstance(result, dict) and result.get('__summary_skipped__') is True:
        return result
    if isinstance(result, list):
        steps = result
    elif isinstance(result, dict) and isinstance(result.get('steps'), list):
        result['case_release_id'] = version_id
        steps = result['steps']
    else:
        raise RuntimeError('历史结果正文结构不受支持，保留原文件并停止迁移')
    for step in steps:
        if not isinstance(step, dict):
            raise RuntimeError('历史结果步骤结构异常')
        if step.get('id') is not None:
            step['id'] = mapped_id(step['id'], step_map)
        if step.get('parameter_id') is not None:
            step['parameter_id'] = mapped_id(step['parameter_id'], scene_map)
        context = step.get('execution_context')
        if isinstance(context, dict) and context.get('case_detailed_id') is not None:
            context['case_detailed_id'] = mapped_id(context['case_detailed_id'], step_map)
    return result


def remap_counting(summary, scene_map):
    result = deepcopy(summary)
    if isinstance(result, dict) and isinstance(result.get('meta'), dict):
        meta = result['meta']
        if 'api_test_point_ids' in meta:
            meta['api_test_point_ids'] = [mapped_id(value, scene_map) for value in meta['api_test_point_ids']]
    return result
