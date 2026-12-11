"""RunPython entry points, using historical apps only. Never invoked during application startup."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Count, Prefetch
from django.db.migrations.exceptions import IrreversibleError

from .info import InfoConversion
from .headers import FrozenHeaders
from .scope import CURRENT_SCOPE, retained_versions, selected_revisions, verify_unique_states, legacy_reference, verify_checkpoint

from .payload import (CONFIG_FIELDS, checksum, configuration, mapped_id, remap_configuration,
                      remap_counting, remap_result, revision_payload, read_result_file, encode_result_file,
                      validate_configuration_step_references)


def require_backup(connection):
    from .backup import require_verified_backup
    return require_verified_backup(connection)

def model(apps, app, name, alias):
    return apps.get_model(app, name).objects.using(alias)


def values_for(model_class, source, excluded=()):
    result = {}
    for field in model_class._meta.concrete_fields:
        if field.name in {'id', 'create_time', 'update_time', *excluded}:
            continue
        if field.name in source:
            result[field.attname] = deepcopy(source[field.name])
        elif field.attname in source:
            result[field.attname] = deepcopy(source[field.attname])
    return result


def model_pages(rows, size=100):
    last = -1
    while keys := list(rows.filter(pk__gt=last).order_by('pk').values_list('pk',flat=True)[:size]):
        # MySQL may put full JSON values in a filesort buffer. Sort only narrow
        # IDs on the server, and fetch the bounded payload batch without ordering.
        yield sorted(rows.filter(pk__in=keys).order_by(),key=lambda row:row.pk)
        last = keys[-1]


class CaseConversion:
    def __init__(self, apps, connection, backup_digest):
        self.apps, self.connection, self.alias, self.backup = apps, connection, connection.alias, backup_digest
        self.cases = model(apps, 'auto_api', 'ApiCase', self.alias)
        self.versions = model(apps, 'auto_api', 'ApiCaseRelease', self.alias)
        self.revisions = model(apps, 'auto_api', 'ApiCaseRevision', self.alias)
        self.steps = model(apps, 'auto_api', 'ApiCaseDetailed', self.alias)
        self.scenes = model(apps, 'auto_api', 'ApiCaseDetailedParameter', self.alias)
        self.info = InfoConversion(apps, connection, backup_digest)
        self.factories = model(apps, 'auto_data_factory', 'DataFactoryCaseConfig', self.alias)
        self.headers = FrozenHeaders(apps, self.alias)

    @property
    def scope(self):
        return self.info.scope

    def required_revisions(self):
        return self.revisions.filter(pk__in=self.scope.case_revision_ids).order_by('pk')

    def preflight(self):
        verify_unique_states(self.versions, 'api_case_id')
        traces = model(self.apps, 'auto_api', 'ApiCaseExecutionTrace', self.alias)
        if traces.filter(finished_at__isnull=True, status__in=[2, 3]).exists():
            raise RuntimeError('仍有未完成 API 执行；迁移不负责停止、删除或重试业务执行')
        details = model(self.apps, 'test_center', 'TestSuiteDetails', self.alias)
        if details.filter(type=1, status__in=[2, 3]).exists():
            raise RuntimeError('仍有排队或进行中的 API 报告明细，请排空后迁移；不会自动取消或猜测其配置')
        self.orphan_factory_ids()
        info_revisions = model(self.apps, 'auto_api', 'ApiInfoRevision', self.alias)
        dependencies = {row.pk: row for row in info_revisions.order_by('pk')}
        info_ids = set(model(self.apps, 'auto_api', 'ApiInfo', self.alias).values_list('pk', flat=True))
        products = dict(self.cases.values_list('pk', 'project_product_id'))
        revision_owners = dict(self.required_revisions().values_list('pk', 'api_case_id'))
        if set(revision_owners) != self.scope.case_revision_ids:
            raise RuntimeError('当前任务依赖的用例修订缺失；不能改绑其他版本')
        if any(owner not in products for owner in revision_owners.values()):
            raise RuntimeError('存在没有主 Case 的旧修订')
        for step in self.steps.filter(release__isnull=True):
            self.info.step_binding(step.api_info_id, step.pinned_api_info_revision_id)
        for revision in self.required_revisions().iterator(chunk_size=100):
            payload = revision_payload(revision)
            validate_configuration_step_references(configuration(payload['api_case']), payload['api_case_detailed'])
            for step in payload['api_case_detailed']:
                stored = dependencies.get(step['api_info_revision_id'])
                if stored is None or stored.api_info_id != step['api_info_id'] or step['api_info_id'] not in info_ids:
                    raise RuntimeError(f'接口修订缺失或归属不一致：case_revision={revision.pk}')
                if stored.snapshot_schema_version != 2 or checksum(stored.payload) != stored.checksum:
                    raise RuntimeError(f'接口修订校验失败：case_revision={revision.pk}')
                self.info.step_binding(step['api_info_id'], step['api_info_revision_id'])
                embedded = step.get('api_info_snapshot')
                if embedded:
                    if embedded.get('payload') != stored.payload or embedded.get('checksum') != stored.checksum:
                        raise RuntimeError(f'内嵌接口快照与接口修订不一致：case_revision={revision.pk}')
        for release in self.scope.case_versions(self.versions).filter(migration_mapping={}).select_related('revision').iterator(chunk_size=100):
            if release.revision_id is None or release.revision.api_case_id != release.api_case_id:
                raise RuntimeError(f'发布记录缺少正确旧修订：release={release.pk}')
        for row in self.versions.exclude(migration_mapping={}).values_list('migration_mapping', flat=True):
            verify_checkpoint(row, self.backup)
        for app, name, case_field, revision_field, release_field in (
                ('task_center', 'TasksDetails', 'api_case_id', 'api_case_revision_id', 'api_case_release_id'),
                ('auto_perf', 'PerfScenario', 'source_api_case_id', 'source_case_revision_id', 'source_case_release_id')):
            for row in model(self.apps, app, name, self.alias).iterator(chunk_size=100):
                revision_id, release_id = getattr(row, revision_field), getattr(row, release_field)
                if not revision_id and not release_id:
                    continue
                selected = self.scope.case_versions(self.versions).filter(api_case_id=getattr(row, case_field))
                if release_id:
                    selected = selected.filter(pk=release_id)
                if revision_id:
                    selected = selected.filter(revision_id=revision_id)
                if not selected.exists() and not (not release_id and revision_id in self.scope.case_revision_ids):
                    raise RuntimeError(f'可执行资产依赖未保留的 Case 版本：{name}={row.pk}，请先确认绑定')

    def orphan_factory_ids(self):
        from django.db.models import Q
        orphan = self.factories.filter(Q(source_type=1) & ~Q(source_id__in=self.cases.values('pk')) |
            Q(source_type=3) & ~Q(source_id__in=self.scenes.values('pk')))
        ids = set(orphan.values_list('pk', flat=True))
        if not ids:
            return []
        # 无主活动行不再用于任何编辑态场景；各保留版本的配置独立取自自己的快照。
        # 整库备份之外再导出精确排除清单，避免把被修改过的残留行冒充某个历史版本。
        backup_path = os.environ.get('MANGO_API_VERSIONS_BACKUP_MANIFEST')
        if backup_path:
            from .backup import write_json
            path = Path(backup_path).parent / 'excluded-orphan-bindings.json'
            value = {'backup': self.backup, 'rows': json.loads(json.dumps(list(orphan.order_by('pk').values()), default=str))}
            if path.exists():
                previous = json.loads(path.read_text())
                if previous.get('backup') != self.backup:
                    raise RuntimeError('孤立绑定排除清单属于其他备份')
            else:
                write_json(path, value)
            return sorted(ids)
        proven = set()
        selected = set(selected_revisions(self.revisions, self.versions).values_list('pk', flat=True))
        current = {row.pk: row for row in orphan}
        for revision in self.revisions.order_by('pk').iterator(chunk_size=100):
            configs = (revision.payload.get('dependencies') or {}).get('data_factory_configs') or []
            for config in configs:
                binding = current.get(config.get('id'))
                if binding is None:
                    continue
                revision_payload(revision)
                if revision.pk in selected:
                    raise RuntimeError(f'当前版本仍依赖孤立数据工厂绑定：binding={binding.pk}')
                values = values_for(self.factories.model, config, ('api_case_release',))
                if any(getattr(binding, key) != value for key, value in values.items()):
                    raise RuntimeError(f'孤立数据工厂绑定与历史快照不一致：binding={binding.pk}')
                if (config.get('source_id') != binding.source_id or config.get('source_type') != binding.source_type
                        or config.get('template', config.get('template_id')) != binding.template_id):
                    raise RuntimeError('孤立数据工厂绑定缺少历史归属证据')
                proven.add(binding.pk)
        if proven != ids:
            raise RuntimeError('存在无法从历史快照核对的孤立数据工厂绑定，需人工确认')
        return sorted(ids)

    def new_version(self, case_id, status, revision_id=None):
        return self.versions.create(api_case_id=case_id, status=status, version_no=None, revision_id=revision_id,
            version_label='', is_current=False, **configuration({}))

    def copy_tree(self, version, payload, fingerprint):
        step_map, scene_map, header_map, execution_map = {}, {}, {}, {}
        product_id = self.cases.get(pk=version.api_case_id).project_product_id
        case_headers_empty = (payload.get('runtime') or {}).get('resolved_front_headers') == {}
        for source in payload['api_case_detailed']:
            execution = deepcopy(source.get('execution_config') or {})
            if case_headers_empty:
                execution['case_headers_empty'] = True
            step = self.steps.create(release_id=version.pk, case_id=version.api_case_id,
                api_info_id=source['api_info_id'], api_info_release_id=self.info.step_binding(source['api_info_id'], source['api_info_revision_id']),
                case_sort=source.get('case_sort'), execution_config=execution)
            step_map[str(source['id'])] = step.pk
            for original in source['api_case_detailed_parameter']:
                values = values_for(self.scenes.model, original, ('case_detailed', 'status', 'update_user'))
                values['is_test_point'] = original.get('is_test_point') is True
                if original.get('headers'):
                    values['headers'] = self.headers.normalize(product_id, original['headers'], original.get('resolved_headers'))
                    header_map[str(original['id'])] = values['headers']
                scene = self.scenes.create(case_detailed_id=step.pk, **values)
                timestamps = {key: original[key] for key in ('create_time', 'update_time')
                    if original.get(key) is not None}
                if timestamps:
                    self.scenes.filter(pk=scene.pk).update(**timestamps)
                scene_map[str(original['id'])] = scene.pk
                if original.get('headers') and original.get('resolved_headers') == {}:
                    execution.setdefault('empty_header_scenario_ids', []).append(scene.pk)
            self.steps.filter(pk=step.pk).update(execution_config=execution)
            execution_map[str(source['id'])] = execution
        config = remap_configuration(configuration(payload['api_case']), step_map)
        config['front_headers'] = self.headers.normalize(product_id, config['front_headers'],
            (payload.get('runtime') or {}).get('resolved_front_headers'))
        configs = (payload.get('dependencies') or {}).get('data_factory_configs') or []
        for original in configs:
            values = values_for(self.factories.model, original, ('api_case_release',))
            if values['source_type'] == 1:
                if int(values['source_id']) != version.api_case_id:
                    raise RuntimeError('数据工厂 Case 归属不一致')
            elif values['source_type'] == 3:
                values['source_id'] = mapped_id(values['source_id'], scene_map)
            else:
                raise RuntimeError('旧 API 修订包含非 API 数据工厂绑定')
            self.factories.create(api_case_release_id=version.pk, **values)
        marker = {'backup': self.backup, 'scope': CURRENT_SCOPE, 'source': fingerprint, 'steps': step_map, 'scenes': scene_map,
            'front_headers':config['front_headers'], 'scene_headers':header_map, 'execution_configs':execution_map,
            'required_dependency':version.pk not in self.scope.current_case_ids}
        self.versions.filter(pk=version.pk).update(**config, migration_mapping=marker)

    def convert_configurations(self):
        orphan_ids = self.orphan_factory_ids()
        self.factories.filter(pk__in=orphan_ids).delete()
        for release in self.scope.case_versions(self.versions).filter(migration_mapping={}).iterator(chunk_size=100):
            with transaction.atomic(using=self.alias):
                payload = revision_payload(self.revisions.get(pk=release.revision_id))
                self.copy_tree(release, payload, f'revision:{release.revision_id}:{checksum(payload)}')
                changes = {}
                if release.status == 'prepublished':
                    changes['version_no'] = None
                if changes:
                    self.versions.filter(pk=release.pk).update(**changes)
                if release.pk not in self.scope.current_case_ids:
                    self.versions.filter(pk=release.pk).update(status='archived',is_current=False)
        for revision in self.required_revisions().iterator(chunk_size=100):
            version = self.scope.case_versions(self.versions).filter(revision_id=revision.pk).first()
            if version is None:
                with transaction.atomic(using=self.alias):
                    version = self.new_version(revision.api_case_id, 'archived', revision.pk)
                    self.scope.case_release_ids.add(version.pk)
                    self.copy_tree(version, revision_payload(revision), f'revision:{revision.pk}:{checksum(revision.payload)}')
            self.revisions.filter(pk=revision.pk).update(migration_release_id=version.pk)
        for case in self.cases.filter(migration_draft__isnull=True).order_by('id').iterator(chunk_size=100):
            with transaction.atomic(using=self.alias):
                version = self.new_version(case.pk, 'draft')
                # 编辑态保留原 PK；预发布和当前正式版的场景已经复制到各自版本。
                steps = self.steps.filter(case_id=case.pk, release__isnull=True)
                step_map = {str(pk): pk for pk in steps.values_list('pk', flat=True)}
                scene_map = {str(pk): pk for pk in self.scenes.filter(case_detailed_id__in=list(step_map)).values_list('pk', flat=True)}
                for step in steps:
                    self.steps.filter(pk=step.pk).update(release_id=version.pk,
                        api_info_release_id=self.info.step_binding(step.api_info_id, step.pinned_api_info_revision_id))
                from django.db.models import Q
                self.factories.filter(api_case_release__isnull=True).filter(
                    Q(source_type=1, source_id=case.pk) | Q(source_type=3, source_id__in=list(scene_map)),
                ).update(api_case_release_id=version.pk)
                config = configuration({key: getattr(case, key) for key in CONFIG_FIELDS})
                marker = {'backup': self.backup, 'scope': CURRENT_SCOPE, 'source': f'draft:{case.pk}', 'steps': step_map, 'scenes': scene_map}
                self.versions.filter(pk=version.pk).update(**config, migration_mapping=marker)
                self.cases.filter(pk=case.pk).update(migration_draft_id=version.pk)

    def binding(self, case_id, revision_id, release_id):
        if release_id is not None:
            version = self.versions.get(pk=release_id, api_case_id=case_id)
            if revision_id is not None and version.revision_id != revision_id:
                raise RuntimeError('同时保存的旧 release/revision 引用不一致')
            if version.pk not in self.scope.case_release_ids:
                return None
        elif revision_id is not None:
            revision = self.revisions.get(pk=revision_id, api_case_id=case_id)
            if revision.migration_release_id is None:
                return None
            version = self.versions.get(pk=revision.migration_release_id)
        else:
            return None
        if version.migration_mapping.get('backup') != self.backup:
            raise RuntimeError('引用未完成转换的版本')
        return version

    def convert_bindings(self):
        from .evidence import preserve_history_enabled, preserve_report_history
        from django.db.models import Q
        for app, name, case_field, revision_field, release_field in (
            ('task_center', 'TasksDetails', 'api_case_id', 'api_case_revision_id', 'api_case_release_id'),
            ('test_center', 'TestSuiteDetails', 'case_id', 'api_case_revision_id', 'api_case_release_id'),
            ('auto_api', 'ModuleCoverageCase', 'api_case_id', 'api_case_revision_id', 'api_case_release_id'),
            ('auto_api', 'ModuleCoverageCaseSnapshot', 'api_case_id', 'api_case_revision_id', 'api_case_release_id'),
            ('auto_perf', 'PerfScenario', 'source_api_case_id', 'source_case_revision_id', 'source_case_release_id'),
        ):
            if name == 'TestSuiteDetails' and preserve_history_enabled():
                preserve_report_history(self.connection, self.backup)
                continue
            rows = model(self.apps, app, name, self.alias)
            for row in rows.filter(Q(**{revision_field + '__isnull': False}) | Q(**{release_field + '__isnull': False})).iterator(chunk_size=100):
                if name == 'TestSuiteDetails' and row.migration_backup == self.backup:
                    continue
                version = self.binding(getattr(row, case_field), getattr(row, revision_field), getattr(row, release_field))
                changes = {release_field: version.pk if version else None}
                if version is None:
                    if name in ('TasksDetails', 'PerfScenario'):
                        raise RuntimeError(f'可执行资产依赖未保留的 Case 版本：{name}={row.pk}，请先确认绑定')
                    changes[revision_field] = None
                # 原统计口径、总数、结果状态保持不变，仅转换精确场景身份。
                if name == 'TestSuiteDetails':
                    if version:
                        changes['summary_data'] = remap_counting(row.summary_data, version.migration_mapping['scenes'])
                    else:
                        summary = deepcopy(row.summary_data or {})
                        summary['legacy_api_version'] = legacy_reference(getattr(row, revision_field), getattr(row, release_field))
                        changes['summary_data'] = summary
                    changes['migration_backup'] = self.backup
                rows.filter(pk=row.pk).update(**changes)

    def convert_evidence(self):
        from .evidence import preserve_history_enabled, preserve_execution_history
        if preserve_history_enabled():
            preserve_execution_history(self.connection, self.backup)
            return
        traces = model(self.apps, 'auto_api', 'ApiCaseExecutionTrace', self.alias)
        results = model(self.apps, 'test_center', 'ExecutionResult', self.alias)
        trace_steps = model(self.apps, 'auto_api', 'ApiCaseExecutionStep', self.alias)
        for trace in traces.order_by('id').iterator(chunk_size=100):
            summary = deepcopy(trace.summary or {})
            if summary.get('relational_migration_backup') == self.backup:
                continue
            version = self.binding(trace.case_id, summary.get('case_revision_id'), summary.get('case_release_id'))
            if version is None:
                if summary.get('case_revision_id') or summary.get('case_release_id'):
                    summary['legacy_api_version'] = legacy_reference(summary.pop('case_revision_id', None), summary.pop('case_release_id', None))
                    summary['relational_migration_backup'] = self.backup
                    traces.filter(pk=trace.pk).update(summary=summary)
                continue  # 没有固定配置的旧编辑态证据只保留历史，不伪造为当前草稿通过。
            mapping = version.migration_mapping
            with transaction.atomic(using=self.alias):
                for step in trace_steps.filter(trace_id=trace.pk).iterator(chunk_size=100):
                    maps = {'api_case_detailed': mapping['steps'], 'api_case_detailed_parameter': mapping['scenes']}
                    if step.detail_ref_type in maps and step.detail_ref_id:
                        trace_steps.filter(pk=step.pk).update(detail_ref_id=str(mapped_id(step.detail_ref_id, maps[step.detail_ref_type])))
                summary.update(case_release_id=version.pk, relational_migration_backup=self.backup)
                traces.filter(pk=trace.pk).update(summary=summary)
        for result in results.filter(target_type='api_case').order_by('id').iterator(chunk_size=100):
            snapshot = deepcopy(result.source_snapshot or {})
            if not isinstance(snapshot, dict):
                raise RuntimeError(f'历史结果来源快照结构异常：result={result.pk}')
            if snapshot.get('relational_migration_backup') == self.backup:
                continue
            version = self.binding(result.target_id, result.revision_id, result.release_id)
            if version is None:
                if result.revision_id or result.release_id:
                    snapshot['legacy_api_version'] = legacy_reference(result.revision_id, result.release_id)
                    snapshot['relational_migration_backup'] = self.backup
                    results.filter(pk=result.pk).update(release_id=None, revision_id=None, source_snapshot=snapshot)
                continue
            values = {'release_id': version.pk, 'revision_id': None}
            mapping = version.migration_mapping
            if result.result_data is not None:
                values['result_data'] = remap_result(result.result_data, version.pk, mapping['steps'], mapping['scenes'])
                values['result_checksum'] = checksum_result(values['result_data'])
                values['result_size'] = len(json.dumps(values['result_data'], ensure_ascii=False, separators=(',', ':')).encode())
            elif result.result_object_key and not result.result_cleaned:
                # 不覆盖旧文件；失败重跑使用内容寻址键，原文件可供备份回滚。
                raw = read_result_file(default_storage.open(result.result_object_key, 'rb'))
                content = remap_result(json.loads(raw), version.pk, mapping['steps'], mapping['scenes'])
                encoded = encode_result_file(json.dumps(content, ensure_ascii=False, separators=(',', ':')).encode())
                key = f'result/relational-migration/{self.backup}/{result.pk}-{hashlib.sha256(encoded).hexdigest()}.json.gz'
                if not default_storage.exists(key):
                    saved = default_storage.save(key, ContentFile(encoded))
                    if saved != key:
                        raise RuntimeError('结果存储重命名了迁移文件，停止避免写错引用')
                with default_storage.open(key, 'rb') as copied:
                    if hashlib.sha256(copied.read()).hexdigest() != hashlib.sha256(encoded).hexdigest():
                        raise RuntimeError('复制后的结果文件校验失败')
                values.update(result_object_key=key, result_file_name=key.rsplit('/', 1)[-1],
                              result_checksum=checksum_result(content), result_size=len(encoded))
            snapshot.update(relational_migration_backup=self.backup,
                            previous_result_object_key=result.result_object_key)
            values['source_snapshot'] = snapshot
            results.filter(pk=result.pk).update(**values)

    def verify(self):
        if self.cases.filter(migration_draft__isnull=True).exists() or self.steps.filter(release__isnull=True).exists():
            raise RuntimeError('仍有 Case 或步骤未绑定草稿/版本')
        if self.required_revisions().filter(migration_release__isnull=True).exists():
            raise RuntimeError('仍有旧修订未转换')
        states = {(row['api_case_id'], row['status']): row['total'] for row in
            (self.versions.filter(status='draft') | retained_versions(self.versions)).order_by().values(
                'api_case_id', 'status').annotate(total=Count('pk'))}
        for case_id in self.cases.values_list('pk', flat=True):
            for status in ('draft', 'published', 'prepublished'):
                count = states.get((case_id, status), 0)
                if (status == 'draft' and count != 1) or count > 1:
                    raise RuntimeError(f'版本状态不唯一：case={case_id}, status={status}')
        scene_relation = self.scenes.model._meta.get_field('case_detailed').remote_field.get_accessor_name()
        selected = (self.versions.filter(status='draft') | self.scope.case_versions(self.versions)).select_related(
            'api_case', 'revision').prefetch_related(Prefetch('steps', queryset=self.steps.order_by('case_sort','id').prefetch_related(
                Prefetch(scene_relation,queryset=self.scenes.order_by('id')))))
        for version in (row for batch in model_pages(selected) for row in batch):
            verify_checkpoint(version.migration_mapping, self.backup)
            if version.migration_mapping.get('backup') != self.backup:
                raise RuntimeError('存在未完成迁移的版本')
            actual_steps = list(version.steps.all())
            steps_by_id = {step.pk:step for step in actual_steps}
            scenes_by_id = {scene.pk:scene for step in actual_steps for scene in getattr(step,scene_relation).all()}
            mapping = version.migration_mapping
            if {step.pk for step in actual_steps} != set(mapping['steps'].values()):
                raise RuntimeError(f'步骤映射或条数不一致：release={version.pk}')
            scene_ids = set(scenes_by_id)
            if scene_ids != set(mapping['scenes'].values()):
                raise RuntimeError(f'场景映射或条数不一致：release={version.pk}')
            if version.revision_id:
                payload = revision_payload(version.revision)
                expected = remap_configuration(configuration(payload['api_case']), version.migration_mapping['steps'])
                expected['front_headers'] = mapping.get('front_headers', expected['front_headers'])
                if (payload.get('runtime') or {}).get('resolved_front_headers') != {}:
                    self.headers.verify(version.api_case.project_product_id, version.front_headers,
                        (payload.get('runtime') or {}).get('resolved_front_headers'))
                if any(getattr(version, key) != value for key, value in expected.items()):
                    raise RuntimeError(f'冻结配置迁移后不一致：release={version.pk}')
                validate_configuration_step_references(
                    {key: getattr(version, key) for key in CONFIG_FIELDS},
                    [{'id': step.pk, 'api_info_id': step.api_info_id} for step in actual_steps])
                for source in payload['api_case_detailed']:
                    step = steps_by_id[mapped_id(source['id'], mapping['steps'])]
                    expected_execution = deepcopy(source.get('execution_config') or {})
                    if (payload.get('runtime') or {}).get('resolved_front_headers') == {}:
                        expected_execution['case_headers_empty'] = True
                    empty_ids = [mapped_id(item['id'],mapping['scenes']) for item in source['api_case_detailed_parameter']
                        if item.get('headers') and item.get('resolved_headers') == {}]
                    if empty_ids:
                        expected_execution['empty_header_scenario_ids'] = empty_ids
                    if ((step.api_info_id, step.api_info_release_id, step.case_sort, step.execution_config)
                            != (source['api_info_id'], self.info.step_binding(source['api_info_id'], source['api_info_revision_id']), source.get('case_sort'),
                                expected_execution)):
                        raise RuntimeError(f'冻结步骤配置不一致：release={version.pk}')
                    for original in source['api_case_detailed_parameter']:
                        scene = scenes_by_id[mapped_id(original['id'], mapping['scenes'])]
                        fields = values_for(self.scenes.model, original, ('case_detailed', 'status', 'update_user'))
                        fields['is_test_point'] = original.get('is_test_point') is True
                        if str(original['id']) in mapping.get('scene_headers', {}):
                            fields['headers'] = mapping['scene_headers'][str(original['id'])]
                            if original.get('resolved_headers') != {}:
                                self.headers.verify(version.api_case.project_product_id,scene.headers,original.get('resolved_headers'))
                        if scene.case_detailed_id != step.pk or any(getattr(scene, key) != value for key, value in fields.items()):
                            raise RuntimeError(f'冻结场景配置不一致：release={version.pk}')
            elif version.status == 'draft':
                case = version.api_case
                expected = configuration({key: getattr(case, key) for key in CONFIG_FIELDS})
                if any(getattr(version, key) != value for key, value in expected.items()):
                    raise RuntimeError('当前 Case 配置在迁移期间发生了写入，不能收口')
        from django.db.models import F
        if self.steps.exclude(case_id=F('release__api_case_id')).exists():
            raise RuntimeError('步骤发生跨 Case 绑定')
        if self.steps.exclude(api_info_id=F('api_info_release__api_info_id')).exists():
            raise RuntimeError('步骤发生跨接口绑定')
        if self.factories.filter(source_type__in=[1, 3], api_case_release__isnull=True).exists():
            raise RuntimeError('仍有 API 数据工厂绑定未归属版本')
        scene_owners = dict(self.scenes.values_list('pk', 'case_detailed__release_id'))
        version_owners = dict(self.versions.values_list('pk', 'api_case_id'))
        for binding in self.factories.filter(source_type__in=[1, 3]).iterator(chunk_size=100):
            expected_owner = (version_owners.get(binding.api_case_release_id) if binding.source_type == 1
                              else binding.api_case_release_id)
            actual_owner = binding.source_id if binding.source_type == 1 else scene_owners.get(binding.source_id)
            if expected_owner != actual_owner:
                raise RuntimeError('数据工厂绑定跨 Case 或跨版本')
        for app, name, field in (('task_center', 'TasksDetails', 'api_case_revision'),
            ('test_center', 'TestSuiteDetails', 'api_case_revision'),
            ('auto_api', 'ModuleCoverageCase', 'api_case_revision'),
            ('auto_api', 'ModuleCoverageCaseSnapshot', 'api_case_revision'),
            ('auto_perf', 'PerfScenario', 'source_case_revision')):
            rows = model(self.apps, app, name, self.alias)
            release_field = 'source_case_release' if name == 'PerfScenario' else 'api_case_release'
            if rows.filter(**{field + '__isnull': False, release_field + '__isnull': True}).exists():
                raise RuntimeError(f'存在尚未转换的旧版本引用：{name}')
            if rows.filter(**{field + '__isnull': False}).exclude(**{
                    field + '_id': F(release_field + '__revision_id')}).exists():
                raise RuntimeError(f'新旧版本引用映射不一致：{name}')
        from .evidence import preserve_history_enabled, verify_preserved_history
        if preserve_history_enabled():
            verify_preserved_history(self.connection, self.backup)
            return
        for trace in model(self.apps, 'auto_api', 'ApiCaseExecutionTrace', self.alias).iterator(chunk_size=100):
            summary = trace.summary or {}
            if (summary.get('case_revision_id') or summary.get('case_release_id')) and summary.get('relational_migration_backup') != self.backup:
                raise RuntimeError(f'执行链路身份尚未转换：trace={trace.pk}')
        for result in model(self.apps, 'test_center', 'ExecutionResult', self.alias).filter(target_type='api_case').iterator(chunk_size=100):
            if (result.revision_id or result.release_id) and (result.source_snapshot or {}).get('relational_migration_backup') != self.backup:
                raise RuntimeError(f'结果身份尚未转换：result={result.pk}')

    def discard_history(self):
        self.versions.exclude(pk__in=self.scope.case_release_ids).exclude(status='draft').delete()


def checksum_result(value):
    if value is None:
        return None
    raw = json.dumps(value, ensure_ascii=False, default=str, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def has_source_data(apps, connection):
    # 全新安装和 Django 测试库没有待转换数据；不能要求它们持有 dev 业务备份。
    return any(model(apps, 'auto_api', name, connection.alias).exists() for name in (
        'ApiCase', 'ApiCaseRevision', 'ApiCaseRelease', 'ApiCaseDetailed', 'ApiCaseDetailedParameter',
        'ApiInfo', 'ApiInfoRevision', 'ApiInfoRelease'))


def convert(apps, schema_editor):
    if not has_source_data(apps, schema_editor.connection):
        return
    backup = require_backup(schema_editor.connection)
    from .batch import enabled, BatchInfo, BatchCase
    info = (BatchInfo if enabled() else InfoConversion)(apps, schema_editor.connection, backup['gzip_sha256'])
    runner = (BatchCase if enabled() else CaseConversion)(apps, schema_editor.connection, backup['gzip_sha256'])
    info.preflight()
    runner.preflight()
    info.convert()
    runner.convert_configurations()
    runner.convert_bindings()
    runner.convert_evidence()
    info.convert_references()
    info.verify()
    runner.verify()
    runner.discard_history()
    info.discard_history()


def verify_before_contract(apps, schema_editor):
    if not has_source_data(apps, schema_editor.connection):
        return
    backup = require_backup(schema_editor.connection)
    from .batch import enabled, BatchInfo, BatchCase
    info = (BatchInfo if enabled() else InfoConversion)(apps, schema_editor.connection, backup['gzip_sha256'])
    runner = (BatchCase if enabled() else CaseConversion)(apps, schema_editor.connection, backup['gzip_sha256'])
    info.verify()
    runner.verify()
    scope = runner.scope
    for name, ids in (('ApiCaseRelease',scope.case_release_ids),('ApiInfoRelease',scope.info_release_ids)):
        rows = model(apps, 'auto_api', name, schema_editor.connection.alias)
        if rows.exclude(pk__in=ids).exclude(status='draft').exists():
            raise RuntimeError(f'仍有范围外版本未清理，不能收口：{name}')
    info.cleanup_old_protocols()


def preflight_guard(apps, schema_editor):
    if has_source_data(apps, schema_editor.connection):
        require_backup(schema_editor.connection)


def restore_from_backup_only(apps, schema_editor):
    raise IrreversibleError('使用 upgrade_api_versions --restore 恢复已验证备份，不做有损反向转换')
