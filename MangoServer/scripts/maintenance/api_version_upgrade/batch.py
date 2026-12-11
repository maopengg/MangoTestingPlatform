"""Bounded bulk configuration conversion for an exclusively owned upgrade target."""
from collections import defaultdict
from copy import deepcopy
import json
import os

from django.db import transaction
from django.db.models import Max, Q

from .convert import CaseConversion, configuration, mapped_id, model, model_pages, revision_payload, values_for
from .headers import FrozenHeaders
from .info import InfoConversion, CONFIG_FIELDS as INFO_FIELDS
from .payload import CONFIG_FIELDS, checksum, remap_configuration
from .scope import CURRENT_SCOPE, verify_checkpoint, verify_unique_states


def enabled():
    return os.environ.get('MANGO_API_VERSIONS_BATCH_CONFIGURATIONS') == '1'


def pages(rows, size=100):
    yield from model_pages(rows,size)


def groups(rows):
    batch, size = [], 0
    for row in rows:
        amount = sum(len(json.dumps(value, ensure_ascii=False, default=str).encode())
                     for key,value in row.__dict__.items() if key != '_state')
        if batch and (len(batch) >= 100 or size + amount > 4 * 1024 * 1024):
            yield batch
            batch, size = [], 0
        batch.append(row)
        size += amount
    if batch:
        yield batch


def insert(rows, values):
    for batch in groups(values):
        rows.bulk_create(batch, batch_size=100)


def update(rows, values, fields):
    for batch in groups(values):
        rows.bulk_update(batch, fields, batch_size=100)


class Ids:
    """Do not reuse deleted IDs or lower the engine's persistent high-water mark."""
    def __init__(self, connection):
        self.connection, self.next = connection, {}

    def take(self, rows):
        table = rows.model._meta.db_table
        if table not in self.next:
            with self.connection.cursor() as cursor:
                cursor.execute('SELECT AUTO_INCREMENT FROM information_schema.TABLES '
                               'WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s', [table])
                high = cursor.fetchone()[0] or 1
            self.next[table] = max(high, (rows.aggregate(value=Max('pk'))['value'] or 0) + 1)
        value = self.next[table]
        self.next[table] += 1
        return value


class BatchHeaders(FrozenHeaders):
    def __init__(self, apps, alias, ids):
        super().__init__(apps, alias)
        self.ids, self.pending = ids, []
        self.assets = {row.pk:row for row in self.rows.order_by('pk')}
        self.exact = {}
        for row in self.assets.values():
            if row.status == 0:
                self.exact.setdefault((row.project_product_id,row.key,row.value),row.pk)

    def resolve(self, product_id, ids):
        keys = {int(value) for value in ids if value is not None}
        selected = [row for row in self.assets.values() if row.pk in keys] if ids else [
            row for row in self.assets.values() if row.project_product_id == product_id and row.status == 1]
        return {row.key:row.value for row in sorted(selected,key=lambda row:row.pk,reverse=True)}

    def normalize(self, product_id, ids, expected):
        if expected is None:
            return list(ids)
        if not isinstance(expected,dict) or any(not isinstance(key,str) or not isinstance(value,str)
                                               for key,value in expected.items()):
            raise RuntimeError('冻结请求头结构无效，不能猜测凭证或键值')
        if self.resolve(product_id,ids) == expected:
            return list(ids)
        result = []
        for key,value in expected.items():
            identity = (product_id,key,value)
            if identity not in self.exact:
                row = self.rows.model(pk=self.ids.take(self.rows),project_product_id=product_id,key=key,value=value,status=0)
                self.pending.append(row)
                self.assets[row.pk] = row
                self.exact[identity] = row.pk
            result.append(self.exact[identity])
        return result

    def flush(self):
        insert(self.rows,self.pending)
        self.pending = []


class BatchInfo(InfoConversion):
    def preflight(self):
        print('批量预检：接口配置',flush=True)
        super().preflight()
        print('批量预检：接口配置通过',flush=True)

    def refresh(self):
        self._inputs = None
        self._draft_protocols = {}
        self._revision_configs = {}

    def inputs(self):
        if getattr(self,'_inputs',None) is None:
            self._draft_protocols,self._revision_configs = {},{}
            protocols = {}
            for name in ('ApiInfoHttpConfig','ApiInfoWebSocketConfig','ApiInfoMcpConfig','ApiInfoGrpcConfig'):
                rows = self.rows(name)
                if name == 'ApiInfoGrpcConfig':
                    rows = rows.select_related('grpc_service','grpc_method')
                protocols[name] = list(rows.order_by('pk'))
                for row in protocols[name]:
                    if row.release_id is None:
                        self._draft_protocols.setdefault((name,row.api_info_id),row)
            self._inputs = (dict(self.infos.order_by().in_bulk()),dict(self.revisions.order_by().in_bulk()),protocols)
        return self._inputs

    def draft_protocol(self, name, info_id):
        self.inputs()
        return self._draft_protocols.get((name,info_id))

    def revision_config(self, revision):
        self.inputs()
        if revision.pk not in self._revision_configs:
            self._revision_configs[revision.pk] = super().revision_config(revision)
        return self._revision_configs[revision.pk]

    def step_binding(self, info_id, revision_id=None):
        infos,revisions,_ = self.inputs()
        if revision_id:
            revision = revisions.get(revision_id)
            if revision is None or revision.api_info_id != info_id:
                raise RuntimeError('接口修订缺失或归属不一致')
            self.revision_config(revision)
            return revision.migration_release_id
        info = infos.get(info_id)
        if info is None:
            raise RuntimeError('接口身份缺失')
        self.draft_config(info)
        return info.migration_frozen_id

    def convert(self):
        self.refresh()

        infos,revisions,_ = self.inputs()
        ids,created,changed,protocols = Ids(self.connection),[],[],defaultdict(list)
        versions = list(self.scope.info_versions(self.versions))

        def new(info_id,status,revision=None):
            row = self.versions.model(pk=ids.take(self.versions),api_info_id=info_id,status=status,
                is_current=False,version_no=None,version_label='',revision_id=revision.pk if revision else None,url='')
            created.append(row)
            if status != 'draft':
                self.scope.info_release_ids.add(row.pk)
            return row

        def configure(version,config,source):
            for key in INFO_FIELDS:
                setattr(version,key,deepcopy(config.get(key,[] if key in ('posterior_json_path','posterior_re') else None)))
            version.url,version.protocol_type = config.get('url') or '',config.get('protocol_type','http')
            version.execution_status = config.get('status',2)
            self.validate_config(config,version.api_info_id)
            name,values = self.config_values(config)
            rows = self.rows(name)
            if 'url' in {field.name for field in rows.model._meta.fields}:
                values['url'] = version.url
            protocols[name].append(rows.model(pk=ids.take(rows),release_id=version.pk,**values))
            version.migration_mapping = {'backup':self.backup,'scope':CURRENT_SCOPE,'source':source,
                'configuration':checksum(config),'required_dependency':version.status == 'archived'}

        for version in versions:
            if version.migration_mapping:
                continue
            revision = revisions[version.revision_id]
            if version.pk not in self.scope.current_info_ids:
                version.status,version.is_current = 'archived',False
            if version.status == 'prepublished':
                version.version_no = None
            configure(version,self.revision_config(revision),f'revision:{revision.pk}')
            changed.append(version)
        represented = {}
        for version in versions:
            represented.setdefault(version.revision_id,version)
        required = []
        restored_times = {}
        for revision_id in sorted(self.scope.info_revision_ids):
            revision = revisions[revision_id]
            version = represented.get(revision_id)
            if version is None:
                version = new(revision.api_info_id,'archived',revision)
                configure(version,self.revision_config(revision),f'revision:{revision.pk}')
                restored_times[version.pk] = revision.create_time
            revision.migration_release_id = version.pk
            required.append(revision)
        updated_infos = []
        for info in infos.values():
            if info.migration_draft_id is None:
                version = new(info.pk,'draft')
                configure(version,self.draft_config(info),f'draft:{info.pk}')
                info.migration_draft_id = version.pk
            if info.pk in self.scope.editing_info_ids and info.migration_frozen_id is None:
                version = new(info.pk,'archived')
                configure(version,self.draft_config(info),f'editing-pin:{info.pk}')
                info.migration_frozen_id = version.pk
            updated_infos.append(info)
        with transaction.atomic(using=self.alias):
            insert(self.versions,created)
            for row in created:
                if row.pk in restored_times:
                    row.create_time = restored_times[row.pk]
            update(self.versions,[row for row in created if row.pk in restored_times],['create_time'])
            update(self.versions,changed,[*INFO_FIELDS,'execution_status','migration_mapping','status','is_current','version_no'])
            for name,rows in protocols.items():
                insert(self.rows(name),rows)
            update(self.revisions,required,['migration_release'])
            update(self.infos,updated_infos,['migration_draft','migration_frozen'])
        self.refresh()
        print(f'批量接口转换完成：新增版本 {len(created)}，更新版本 {len(changed)}',flush=True)

    def verify(self):
        self.refresh()
        infos,revisions,protocols = self.inputs()
        if any(info.migration_draft_id is None for info in infos.values()) or any(
                revisions[pk].migration_release_id is None for pk in self.scope.info_revision_ids):
            raise RuntimeError('仍有未迁移接口身份/修订')
        versions = list((self.versions.filter(status='draft') | self.scope.info_versions(self.versions)).order_by())
        drafts = defaultdict(int)
        for version in versions:
            if version.status == 'draft':
                drafts[version.api_info_id] += 1
        if any(drafts[key] != 1 for key in infos):
            raise RuntimeError('接口版本状态不唯一')
        verify_unique_states(self.versions,'api_info_id')
        configured = {name:{row.release_id:row for row in rows if row.release_id is not None} for name,rows in protocols.items()}
        for version in versions:
            marker = version.migration_mapping
            verify_checkpoint(marker,self.backup)
            if marker.get('backup') != self.backup:
                raise RuntimeError('接口版本未验证')
            source = self.revision_config(revisions[version.revision_id]) if version.revision_id else self.draft_config(infos[version.api_info_id])
            if checksum(source) != marker['configuration'] or version.execution_status != source.get('status',2):
                raise RuntimeError('接口源配置或执行状态不一致')
            for field in INFO_FIELDS:
                expected = source.get(field,[] if field in ('posterior_json_path','posterior_re') else None)
                if field == 'protocol_type':
                    expected = expected or 'http'
                if field == 'url':
                    expected = expected or ''
                if getattr(version,field) != expected:
                    raise RuntimeError(f'接口版本配置转换不一致：release={version.pk}, field={field}')
            name,expected = self.config_values(source)
            actual = configured[name].get(version.pk)
            if actual is None or any(getattr(actual,key) != value for key,value in expected.items()):
                raise RuntimeError(f'接口协议配置转换不一致：release={version.pk}')
        print(f'接口逐字段校验通过：{len(versions)} 个版本',flush=True)


class BatchCase(CaseConversion):
    def __init__(self,apps,connection,backup):
        super().__init__(apps,connection,backup)
        self.info = BatchInfo(apps,connection,backup)
        self.ids = Ids(connection)
        self.headers = BatchHeaders(apps,self.alias,self.ids)
        self.copied = 0

    def preflight(self):
        print('批量预检：Case 配置和依赖',flush=True)
        super().preflight()
        print('批量预检：Case 配置和依赖通过',flush=True)

    def convert_configurations(self):
        self.info.refresh()
        self.factories.filter(pk__in=self.orphan_factory_ids()).delete()
        products = dict(self.cases.values_list('pk','project_product_id'))

        def copy_batch(jobs,new_versions=()):
            steps,scenes,factories,times = [],[],[],{}
            for version,payload,fingerprint in jobs:
                step_map,scene_map,header_map,execution_map = {},{},{},{}
                product = products[version.api_case_id]
                empty = (payload.get('runtime') or {}).get('resolved_front_headers') == {}
                for source in payload['api_case_detailed']:
                    execution = deepcopy(source.get('execution_config') or {})
                    if empty:
                        execution['case_headers_empty'] = True
                    step = self.steps.model(pk=self.ids.take(self.steps),release_id=version.pk,case_id=version.api_case_id,
                        api_info_id=source['api_info_id'],api_info_release_id=self.info.step_binding(source['api_info_id'],source['api_info_revision_id']),
                        case_sort=source.get('case_sort'),execution_config=execution)
                    steps.append(step)
                    step_map[str(source['id'])] = step.pk
                    for original in source['api_case_detailed_parameter']:
                        values = values_for(self.scenes.model,original,('case_detailed','status','update_user'))
                        values['is_test_point'] = original.get('is_test_point') is True
                        if original.get('headers'):
                            values['headers'] = self.headers.normalize(product,original['headers'],original.get('resolved_headers'))
                            header_map[str(original['id'])] = values['headers']
                        scene = self.scenes.model(pk=self.ids.take(self.scenes),case_detailed_id=step.pk,**values)
                        scenes.append(scene)
                        scene_map[str(original['id'])] = scene.pk
                        times[scene.pk] = {key:original[key] for key in ('create_time','update_time') if original.get(key) is not None}
                        if original.get('headers') and original.get('resolved_headers') == {}:
                            execution.setdefault('empty_header_scenario_ids',[]).append(scene.pk)
                    execution_map[str(source['id'])] = execution
                config = remap_configuration(configuration(payload['api_case']),step_map)
                config['front_headers'] = self.headers.normalize(product,config['front_headers'],
                    (payload.get('runtime') or {}).get('resolved_front_headers'))
                for original in (payload.get('dependencies') or {}).get('data_factory_configs') or []:
                    values = values_for(self.factories.model,original,('api_case_release',))
                    if values['source_type'] == 1:
                        if int(values['source_id']) != version.api_case_id:
                            raise RuntimeError('数据工厂 Case 归属不一致')
                    elif values['source_type'] == 3:
                        values['source_id'] = mapped_id(values['source_id'],scene_map)
                    else:
                        raise RuntimeError('旧 API 修订包含非 API 数据工厂绑定')
                    factories.append(self.factories.model(pk=self.ids.take(self.factories),api_case_release_id=version.pk,**values))
                for key,value in config.items():
                    setattr(version,key,value)
                version.migration_mapping = {'backup':self.backup,'scope':CURRENT_SCOPE,'source':fingerprint,
                    'steps':step_map,'scenes':scene_map,'front_headers':config['front_headers'],
                    'scene_headers':header_map,'execution_configs':execution_map,
                    'required_dependency':version.pk not in self.scope.current_case_ids}
                if version.pk not in self.scope.current_case_ids:
                    version.status,version.is_current = 'archived',False
                if version.status == 'prepublished':
                    version.version_no = None
            with transaction.atomic(using=self.alias):
                insert(self.versions,list(new_versions))
                self.headers.flush()
                insert(self.steps,steps)
                insert(self.scenes,scenes)
                timed = []
                for scene in scenes:
                    if times[scene.pk]:
                        for key,value in times[scene.pk].items():
                            setattr(scene,key,value)
                        timed.append(scene)
                update(self.scenes,timed,['create_time','update_time'])
                insert(self.factories,factories)
                update(self.versions,[job[0] for job in jobs],[*CONFIG_FIELDS,'migration_mapping','status','is_current','version_no'])
            self.copied += len(jobs)
            print(f'保留版本已转换：{self.copied}',flush=True)

        for versions in pages(self.scope.case_versions(self.versions).filter(migration_mapping={})):
            revisions = self.revisions.order_by().in_bulk([row.revision_id for row in versions])
            copy_batch([(row,revision_payload(revisions[row.revision_id]),
                f'revision:{row.revision_id}:{checksum(revision_payload(revisions[row.revision_id]))}') for row in versions])
        represented = {row.revision_id:row.pk for row in self.scope.case_versions(self.versions).order_by('-pk')}
        for revisions in pages(self.required_revisions()):
            new,jobs = [],[]
            for revision in revisions:
                if revision.pk not in represented:
                    version = self.versions.model(pk=self.ids.take(self.versions),api_case_id=revision.api_case_id,
                        status='archived',version_no=None,revision_id=revision.pk,version_label='',is_current=False,**configuration({}))
                    new.append(version)
                    self.scope.case_release_ids.add(version.pk)
                    represented[revision.pk] = version.pk
                    jobs.append((version,revision_payload(revision),f'revision:{revision.pk}:{checksum(revision.payload)}'))
                revision.migration_release_id = represented[revision.pk]
            if jobs:
                copy_batch(jobs,new)
            update(self.revisions,revisions,['migration_release'])
        for cases in pages(self.cases.filter(migration_draft__isnull=True)):
            original_steps = list(self.steps.filter(case_id__in=[row.pk for row in cases],release__isnull=True))
            scenes_by_step = defaultdict(list)
            for pk,step_id in self.scenes.filter(case_detailed_id__in=[row.pk for row in original_steps]).values_list('pk','case_detailed_id'):
                scenes_by_step[step_id].append(pk)
            drafts,scene_owners = [],{}
            for case in cases:
                steps = [row for row in original_steps if row.case_id == case.pk]
                step_map = {str(row.pk):row.pk for row in steps}
                scene_map = {str(pk):pk for row in steps for pk in scenes_by_step[row.pk]}
                draft = self.versions.model(pk=self.ids.take(self.versions),api_case_id=case.pk,status='draft',version_no=None,
                    version_label='',is_current=False,**configuration({key:getattr(case,key) for key in CONFIG_FIELDS}),
                    migration_mapping={'backup':self.backup,'scope':CURRENT_SCOPE,'source':f'draft:{case.pk}','steps':step_map,'scenes':scene_map})
                drafts.append(draft)
                case.migration_draft_id = draft.pk
                for step in steps:
                    step.release_id = draft.pk
                    step.api_info_release_id = self.info.step_binding(step.api_info_id,step.pinned_api_info_revision_id)
                scene_owners.update({pk:draft.pk for pk in scene_map.values()})
            configs = list(self.factories.filter(api_case_release__isnull=True).filter(
                Q(source_type=1,source_id__in=[row.pk for row in cases]) | Q(source_type=3,source_id__in=list(scene_owners))))
            case_versions = {row.api_case_id:row.pk for row in drafts}
            for config in configs:
                config.api_case_release_id = case_versions[config.source_id] if config.source_type == 1 else scene_owners[config.source_id]
            with transaction.atomic(using=self.alias):
                insert(self.versions,drafts)
                update(self.steps,original_steps,['release','api_info_release'])
                update(self.factories,configs,['api_case_release'])
                update(self.cases,cases,['migration_draft'])
            print(f'编辑态批次转换完成：{len(cases)} 个 Case',flush=True)

    def convert_bindings(self):
        from .evidence import preserve_history_enabled, preserve_report_history
        if not preserve_history_enabled():
            return super().convert_bindings()
        versions = self.versions.order_by().in_bulk()
        revisions = {
            pk:(owner,release) for pk,owner,release in self.revisions.values_list('pk','api_case_id','migration_release_id')}
        for app,name,owner_field,revision_field,release_field in (
            ('task_center','TasksDetails','api_case_id','api_case_revision_id','api_case_release_id'),
            ('auto_api','ModuleCoverageCase','api_case_id','api_case_revision_id','api_case_release_id'),
            ('auto_api','ModuleCoverageCaseSnapshot','api_case_id','api_case_revision_id','api_case_release_id'),
            ('auto_perf','PerfScenario','source_api_case_id','source_case_revision_id','source_case_release_id')):
            rows = model(self.apps,app,name,self.alias)
            for batch in pages(rows.filter(Q(**{revision_field+'__isnull':False}) | Q(**{release_field+'__isnull':False})).only('pk',owner_field,revision_field,release_field)):
                for row in batch:
                    owner,revision_id,release_id = getattr(row,owner_field),getattr(row,revision_field),getattr(row,release_field)
                    version = None
                    if release_id is not None:
                        version = versions.get(release_id)
                        if version is None or version.api_case_id != owner or (revision_id is not None and version.revision_id != revision_id):
                            raise RuntimeError('旧版本归属或 release/revision 引用不一致')
                        if version.pk not in self.scope.case_release_ids:
                            version = None
                    elif revision_id is not None:
                        revision = revisions.get(revision_id)
                        if revision is None or revision[0] != owner:
                            raise RuntimeError('旧修订归属不一致')
                        version = versions.get(revision[1])
                    if version is None:
                        if name in ('TasksDetails','PerfScenario'):
                            raise RuntimeError('可执行资产依赖未保留的 Case 版本')
                        setattr(row,revision_field,None)
                    elif version.migration_mapping.get('backup') != self.backup:
                        raise RuntimeError('引用未完成转换的版本')
                    setattr(row,release_field,version.pk if version else None)
                update(rows,batch,[revision_field.removesuffix('_id'),release_field.removesuffix('_id')])
        preserve_report_history(self.connection,self.backup)

    def verify(self):
        self.info.refresh()
        self.headers = BatchHeaders(self.apps,self.alias,self.ids)
        result = super().verify()
        print('Case 逐字段、归属和执行证据隔离校验通过',flush=True)
        return result
