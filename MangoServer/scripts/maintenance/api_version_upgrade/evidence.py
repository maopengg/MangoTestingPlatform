"""Preserve pre-upgrade evidence without reading or rewriting result objects."""
import os


def preserve_history_enabled():
    return os.environ.get('MANGO_API_VERSIONS_PRESERVE_HISTORICAL_EVIDENCE') == '1'


def preserve_rows(connection, table, metadata, revision, release, backup, where='1=1', clear_fields=True):
    quoted = connection.ops.quote_name
    table, metadata = quoted(table), quoted(metadata)
    revision_value = revision if revision.startswith('JSON_EXTRACT(') else quoted(revision)
    release_value = release if release.startswith('JSON_EXTRACT(') else quoted(release)
    # Only migration-internal constant table/column expressions enter this SQL.
    with connection.cursor() as cursor:
        cursor.execute(f'SELECT COUNT(*) FROM {table} WHERE ({where}) AND '
                       f'{metadata} IS NOT NULL AND JSON_TYPE({metadata}) NOT IN (%s,%s)', ['OBJECT','NULL'])
        if cursor.fetchone()[0]:
            raise RuntimeError('迁移前历史元数据不是对象，不能覆盖原文')
        base = f'CASE WHEN JSON_TYPE({metadata})=\'OBJECT\' THEN {metadata} ELSE JSON_OBJECT() END'
        legacy = f'JSON_OBJECT(\'revision_id\',{revision_value},\'release_id\',{release_value},\'configuration_migrated\',CAST(\'false\' AS JSON))'
        document = f'JSON_SET({base},\'$.legacy_api_version\',{legacy},\'$.relational_migration_backup\',%s)'
        if not clear_fields:
            document = f'JSON_REMOVE({document},\'$.case_revision_id\',\'$.case_release_id\')'
        assignments = [f'{metadata}={document}']
        if clear_fields:
            assignments += [f'{quoted(revision)}=NULL',f'{quoted(release)}=NULL']
        if table == quoted('execution_result'):
            assignments.append('is_latest=0')
        if table == quoted('test_suite_details'):
            assignments.append('migration_backup=%s')
        values = [backup] + ([backup] if table == quoted('test_suite_details') else []) + [backup]
        # Assign metadata before clearing reference fields; old IDs remain auditable.
        cursor.execute(f'UPDATE {table} SET '+','.join(assignments)+f' WHERE ({where}) AND '
            f'COALESCE(JSON_UNQUOTE(JSON_EXTRACT({metadata},\'$.relational_migration_backup\')),\'\')<>%s', values)
        return cursor.rowcount


def preserve_report_history(connection, backup):
    return preserve_rows(connection, 'test_suite_details', 'summary_data',
                         'api_case_revision_id', 'api_case_release_id', backup, where='type=1')


def preserve_execution_history(connection, backup):
    traces = preserve_rows(connection, 'api_case_execution_trace', 'summary',
        "JSON_EXTRACT(summary,'$.case_revision_id')", "JSON_EXTRACT(summary,'$.case_release_id')",
        backup, clear_fields=False)
    results = preserve_rows(connection, 'execution_result', 'source_snapshot', 'revision_id', 'release_id', backup,
                            where="target_type IN ('api_case','api_info')")
    return {'traces':traces,'results':results}


def verify_preserved_history(connection, backup):
    for table, metadata, where, references in [
            ('test_suite_details','summary_data','type=1','api_case_revision_id IS NOT NULL OR api_case_release_id IS NOT NULL'),
            ('execution_result','source_snapshot',"target_type IN ('api_case','api_info')",'revision_id IS NOT NULL OR release_id IS NOT NULL'),
            ('api_case_execution_trace','summary','1=1',"JSON_EXTRACT(summary,'$.case_revision_id') IS NOT NULL OR JSON_EXTRACT(summary,'$.case_release_id') IS NOT NULL")]:
        with connection.cursor() as cursor:
            cursor.execute(f'SELECT COUNT(*) FROM `{table}` WHERE ({where}) AND (({references}) OR '
                f'COALESCE(JSON_UNQUOTE(JSON_EXTRACT(`{metadata}`,\'$.relational_migration_backup\')),\'\')<>%s OR '
                f'COALESCE(JSON_TYPE(JSON_EXTRACT(`{metadata}`,\'$.legacy_api_version\')),\'\')<>\'OBJECT\')', [backup])
            if cursor.fetchone()[0]:
                raise RuntimeError(f'迁移前历史标记或引用隔离不完整：{table}')
