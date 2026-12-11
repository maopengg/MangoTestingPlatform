"""Create a new local-only legacy fixture database. Never modify an existing DB."""
import argparse
import configparser
from pathlib import Path
import os
import sys

def seed(apps, alias, *, with_required_history=False):
    from .payload import checksum
    def rows(name, app='auto_api'):
        return apps.get_model(app, name).objects.using(alias)
    rows('User', 'auto_user').create(id=1, username='upgrade-fixture', name='Fixture', password='unused')
    rows('Project', 'test_center').create(id=1, name='Fixture project')
    rows('ProjectProduct', 'test_center').create(id=1, name='Fixture product', project_id=1)
    rows('ProductModule', 'test_center').create(id=1, project_product_id=1, name='Fixture module')
    rows('FileData', 'test_center').create(id=1, name='fixture-descriptor', type=0, test_file='fixture.pb')
    rows('GrpcServiceDefinition').create(id=1, name='Fixture service', service_name='Fixture', descriptor_file_id=1)
    rows('GrpcMethodDefinition').create(id=1, service_id=1, name='Get', full_method='/example.Fixture/Get',
        request_message='Request', response_message='Response')
    protocols = ('http', 'sse', 'websocket', 'mcp', 'grpc')
    steps = []
    rows('ApiCase').create(id=1, project_product_id=1, module_id=1, case_people_id=1,
        name='Fixture Case', front_custom=[{'key': 'source', 'value': 'draft'}])
    for index, protocol in enumerate(protocols, 1):
        rows('ApiInfo').create(id=index, project_product_id=1, module_id=1, name=f'Fixture {protocol}',
            protocol_type=protocol, url='/editing')
        config = {'url': '/frozen', 'protocol_type': protocol, 'method': 0,
            'posterior_json_path': [], 'posterior_re': [], 'posterior_func': None, 'status': 1}
        if protocol == 'mcp':
            binding = {'tool_name': 'echo', 'tool_type': 'tool', 'server_url': 'https://example.com/mcp',
                'mcp_config': {'body_config': {'source_type': 'value', 'body': {'value': 'frozen'}}},
                'input_schema': {'type': 'object'}, 'output_schema': None, 'schema_hash': None}
            rows('ApiInfoMcpConfig').create(api_info_id=index,
                binding_snapshot={key: value for key, value in binding.items() if key not in
                    ('mcp_config', 'input_schema', 'output_schema', 'schema_hash')},
                mcp_config=binding['mcp_config'], input_schema=binding['input_schema'])
            config['mcp_binding'] = binding
        elif protocol == 'grpc':
            binding = {'service_id': 1, 'method_id': 1, 'descriptor_file_id': 1,
                'full_method': '/example.Fixture/Get', 'request_message': 'Request', 'response_message': 'Response',
                'grpc_config': {'body_config': {'body': {'value': 'frozen'}}}}
            rows('ApiInfoGrpcConfig').create(api_info_id=index, grpc_service_id=1, grpc_method_id=1,
                full_method=binding['full_method'], request_message='Request', response_message='Response',
                grpc_config=binding['grpc_config'])
            config['grpc_binding'] = binding
        else:
            model = 'ApiInfoWebSocketConfig' if protocol == 'websocket' else 'ApiInfoHttpConfig'
            fields = {'api_info_id': index, 'url': '/editing', 'headers': {'X-Source': 'draft'}}
            if protocol != 'websocket':
                fields['method'] = 0
            rows(model).create(**fields)
            config.update(headers={'X-Source': 'frozen'}, params=None, is_text_params=1, body_type='none',
                body_config=None, sse_config=None)
        payload = {'api_info': config, 'runtime': {}}
        rows('ApiInfoRevision').create(id=index, api_info_id=index, revision_no=1,
            snapshot_schema_version=2, payload=payload, checksum=checksum(payload))
        rows('ApiInfoRelease').create(id=100 + index, api_info_id=index, revision_id=index,
            version_no=1, version_label='V1', is_current=True)
        step_id, scene_id = index * 10, index * 10 + 1
        rows('ApiCaseDetailed').create(id=step_id, case_id=1, api_info_id=index,
            pinned_api_info_revision_id=index, case_sort=index)
        rows('ApiCaseDetailedParameter').create(id=scene_id, case_detailed_id=step_id,
            name=f'Fixture scenario {protocol}', is_test_point=index % 2 == 1)
        steps.append({'id': step_id, 'logical_id': f'step-{step_id}', 'api_info_id': index,
            'api_info_revision_id': index, 'case_sort': index,
            'api_case_detailed_parameter': [{'id': scene_id, 'case_detailed': step_id,
                'name': f'Frozen scenario {protocol}', 'headers': [], 'is_test_point': index % 2 == 1}]})
    payload = {'api_case': {'id': 1, 'front_custom': [{'key': 'source', 'value': 'frozen'}]},
        'api_case_detailed': steps, 'runtime': {}, 'dependencies': {'data_factory_configs': []}}
    rows('DataFactoryEntity', 'auto_data_factory').create(id=1, project_product_id=1, name='Fixture entity')
    rows('DataFactoryTemplate', 'auto_data_factory').create(id=1, project_product_id=1,
        entity_id=1, name='Fixture template')
    for kind, source in ((1, 1), (3, 11)):
        rows('DataFactoryCaseConfig', 'auto_data_factory').create(source_type=kind, source_id=source,
            template_id=1, name='Fixture binding')
        payload['dependencies']['data_factory_configs'].append({'source_type': kind, 'source_id': source,
            'template_id': 1, 'name': 'Frozen binding', 'stage': 1, 'sort': 0})
    rows('ApiCaseRevision').create(id=1, api_case_id=1, revision_no=1,
        snapshot_schema_version=2, payload=payload, checksum=checksum(payload))
    rows('ApiCaseRelease').create(id=77, api_case_id=1, revision_id=1,
        version_no=1, version_label='V1', is_current=True)
    from copy import deepcopy
    for revision_id, status in ((2, 'prepublished'), (3, 'published')):
        source = deepcopy(payload)
        source['api_case']['front_custom'] = [{'key': 'source', 'value': status}]
        rows('ApiCaseRevision').create(id=revision_id, api_case_id=1, revision_no=revision_id,
            snapshot_schema_version=2, payload=source, checksum=checksum(source))
        rows('ApiCaseRelease').create(id=76 + revision_id, api_case_id=1, revision_id=revision_id,
            version_no=revision_id, version_label=f'V{revision_id}', status=status, is_current=False)
    rows('Tasks', 'task_center').create(id=1, project_product_id=1, case_people_id=1, name='Fixture task')
    rows('TasksDetails', 'task_center').create(task_id=1, type=1, api_case_id=1,
        api_case_revision_id=1, api_case_release_id=77)
    if with_required_history:
        rows('TasksDetails', 'task_center').create(id=2,task_id=1,type=1,api_case_id=1,
            api_case_revision_id=3,api_case_release_id=79)
        unused = deepcopy(payload)
        unused['api_case']['front_custom'] = [{'key':'source','value':'unreferenced'}]
        rows('ApiCaseRevision').create(id=4,api_case_id=1,revision_no=4,
            payload=unused,checksum=checksum(unused))
        rows('ApiCaseRelease').create(id=80,api_case_id=1,revision_id=4,
            version_no=4,version_label='V4',is_current=False)
    rows('TestSuite', 'test_center').create(id=1, project_product_id=1, test_env=0, user_id=1, status=1, is_notice=0)
    rows('TestSuiteDetails', 'test_center').create(id=1, test_suite_id=1, type=1, project_product_id=1,
        test_env=0, case_id=1, status=1, retry=0, case_sum=3, success=3, api_case_revision_id=1,
        api_case_release_id=77, summary_data={'meta': {'api_test_point_ids': [11,31,51], 'api_test_point_count': 3}})
    rows('ExecutionResult', 'test_center').create(id=1, source_type='report', target_type='api_case',
        target_id=1, revision_id=1, release_id=77, status=1,
        result_data={'steps': [{'id': 10, 'parameter_id': 11, 'response': {'json': {'id': 10}}}]})
    rows('ExecutionResult', 'test_center').create(id=2, source_type='mcp', target_type='api_info',
        target_id=1, revision_id=1, release_id=101, status=1)
    rows('EvaluationCase', 'evaluation').create(id=1, project_product_id=1, name='Fixture evaluation',
        config={'target': {'binding': {'type': 'api_info', 'ref_id': 1,
            'version_ref': {'kind': 'api_info_revision', 'id': 1}}}})
    rows('EvaluationDataset', 'evaluation').create(id=1, name='Fixture dataset')
    rows('EvaluationDatasetVersion', 'evaluation').create(id=1, dataset_id=1, version_no=1,
        schema_snapshot={'workflow': {'bindings': [{'resource': 'reference', 'project_product_id': 1,
            'ref_id': 1, 'revision_id': 1}]}})
    rows('EvaluationDatasetItem', 'evaluation').create(id=1, dataset_version_id=1,
        data_source={'kind': 'api_info', 'binding': {'resource': 'reference', 'project_product_id': 1,
            'ref_id': 1, 'revision_id': 1}})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--defaults-file', required=True)
    parser.add_argument('--verify', action='store_true', help='只验收已升级的本机夹具库，不建库、不写数据')
    parser.add_argument('--with-required-history',action='store_true',help='增加固定旧版本任务，验证最小依赖闭包')
    options = parser.parse_args()
    if not options.database.startswith('mango_api_upgrade_') or not options.database.replace('_', '').isalnum():
        parser.error('仅允许新建 mango_api_upgrade_ 前缀的本机数据库')
    config = configparser.ConfigParser(interpolation=None)
    config.read(options.defaults_file)
    if config.get('client', 'host', fallback='localhost').strip('"\'') not in ('localhost', '127.0.0.1', '::1'):
        parser.error('禁止远端数据库')
    if not options.verify:
        import pymysql
        client = pymysql.connect(read_default_file=options.defaults_file)
        with client.cursor() as cursor:
            cursor.execute(f'CREATE DATABASE `{options.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
        client.close()
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    os.environ.setdefault('DJANGO_ENV', 'dev')
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'src.settings')
    import django
    django.setup()
    from django.db.migrations.loader import MigrationLoader
    from django.db.migrations.recorder import MigrationRecorder
    from src.apps.system.management.commands.upgrade_api_versions import Command
    from .baseline import BASELINE
    connection = Command().connection({'local_database': options.database, 'defaults_file': options.defaults_file})
    if options.verify:
        print(verify_fixture(connection,with_required_history=options.with_required_history))
        return
    loader = MigrationLoader(None, ignore_no_migrations=True)
    state = loader.project_state(BASELINE)
    with connection.cursor() as cursor:
        cursor.execute('SET FOREIGN_KEY_CHECKS=0')
    with connection.schema_editor() as editor:
        for model in state.apps.get_models():
            editor.create_model(model)
    with connection.cursor() as cursor:
        cursor.execute('SET FOREIGN_KEY_CHECKS=1')
    recorder = MigrationRecorder(connection)
    for key in sorted(set(node for leaf in BASELINE for node in loader.graph.forwards_plan(leaf))):
        recorder.record_applied(*key)
    from django.db import transaction
    with transaction.atomic(using=connection.alias):
        seed(state.apps, connection.alias,with_required_history=options.with_required_history)
    print(f'Created local legacy fixture: {options.database}; {len(connection.introspection.table_names())} tables')

def verify_fixture(connection,*,with_required_history=False):
    from django.db import connections
    from src.apps.auto_api.models import ApiCaseRelease, ApiInfoRelease, ApiCaseDetailedParameter
    from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
    from src.apps.auto_api.services.api_info.runtime import ApiInfoRuntimeService
    from src.apps.data_factory.models import DataFactoryCaseConfig
    from src.apps.test_center.models import TestSuiteDetails, ExecutionResult
    from src.apps.evaluation.models import EvaluationCase, EvaluationDatasetVersion, EvaluationDatasetItem
    original = connections['default']
    connections['default'] = connection
    try:
        tables = connection.introspection.table_names()
        assert 'api_case_revision' not in tables and 'api_info_revision' not in tables
        expected_versions=4 if with_required_history else 3
        assert ApiCaseRelease.objects.count() == expected_versions
        assert ApiInfoRelease.objects.count() == 10
        assert ApiCaseDetailedParameter.objects.count() == expected_versions*5
        assert DataFactoryCaseConfig.objects.count() == expected_versions*2
        assert set(ApiCaseRelease.objects.values_list('status', flat=True)) == ({'draft','prepublished','published','archived'}
            if with_required_history else {'draft','prepublished','published'})
        if with_required_history:
            from src.apps.task_center.models import TasksDetails
            assert TasksDetails.objects.get(pk=2).api_case_release_id==79
            assert ApiCaseRelease.objects.get(pk=79).status=='archived'
            assert not ApiCaseRelease.objects.filter(pk=80).exists()
        else:
            assert not ApiCaseRelease.objects.filter(pk=79).exists()
        assert not ApiInfoRelease.objects.exclude(status__in=['draft', 'prepublished', 'published']).exists()
        frozen = ApiCaseVersionSelector.configuration(ApiCaseVersionSelector.versions().get(pk=77))
        assert frozen['configuration']['front_custom'] == [{'key': 'source', 'value': 'frozen'}]
        assert len(frozen['steps']) == 5
        assert len({step['api_info_configuration']['protocol_type'] for step in frozen['steps']}) == 5
        for info_id in range(1, 6):
            current, _ = ApiInfoRuntimeService.resolve_payload(info_id)
            published, _ = ApiInfoRuntimeService.resolve_payload(info_id, release_id=100 + info_id)
            assert current['url'] == '/editing' and published['url'] == '/frozen'
        detail = TestSuiteDetails.objects.get(pk=1)
        assert (detail.api_case_release_id, detail.case_sum, detail.success, detail.status) == (77, 3, 3, 1)
        evidence = ExecutionResult.objects.get(pk=1).result_data['steps'][0]
        assert evidence['id'] != 10 and evidence['response']['json']['id'] == 10
        assert ExecutionResult.objects.get(pk=2).release_id == 101
        target = EvaluationCase.objects.get(pk=1).config['target']['binding']['version_ref']
        assert target['kind'] == 'api_info_release' and ApiInfoRelease.objects.filter(pk=target['id']).exists()
        assert EvaluationDatasetVersion.objects.get(pk=1).schema_snapshot['workflow']['bindings'][0]['release_id'] == 101
        assert EvaluationDatasetItem.objects.get(pk=1).data_source['binding']['release_id'] == 101
        return {'verified': True, 'protocols': 5, 'case_versions': expected_versions, 'interface_versions': 10,
                'scenes': expected_versions*5, 'factory_bindings': expected_versions*2, 'report_counts_preserved': True,
                'required_history_preserved':with_required_history,
                'business_ids_preserved': True, 'evaluation_bindings_verified': True}
    finally:
        connections['default'] = original

if __name__ == '__main__':
    main()
