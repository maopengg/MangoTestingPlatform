from src.apps.data_factory.exceptions import DataFactoryError, DATA_FACTORY_ES_CLEANUP_OWNERSHIP_INVALID
from src.apps.data_factory.models import DataFactoryEntity, DataFactoryField
from src.apps.data_factory.schemas.cleanup_resource import EsCleanupLineageRow, EsCleanupMemberSource
from src.apps.data_factory.selectors.querysets import DataFactoryQuerySelector
from src.apps.data_factory.services.cleanup.cleanup_lineage import CleanupLineageService
from src.apps.data_factory.services.execution.execution_snapshot import get_insert_snapshot


class CleanupMembershipService:
    @staticmethod
    def reject():
        error = DataFactoryError(DATA_FACTORY_ES_CLEANUP_OWNERSHIP_INVALID)
        error.msg += '。组内成员归属或SQL零残留证据不足，禁止删除整组ES文档'
        raise error

    @classmethod
    def sources(cls, rule, entity, product_id):
        if entity.id not in rule.entity_ids:
            cls.reject()
        sources = []
        for entity_id in rule.entity_ids:
            member = DataFactoryEntity.objects.filter(id=entity_id, project_product_id=product_id,
                datasource_alias_id=entity.datasource_alias_id).first()
            if member is None:
                cls.reject()
            fields = set(DataFactoryField.objects.filter(entity_id=entity_id).values_list('name', flat=True))
            if not {rule.id_field, rule.group_field, rule.tenant_field, member.primary_key} <= fields:
                cls.reject()
            sources.append(EsCleanupMemberSource(entity_id=entity_id, table_name=member.table_name,
                schema_name=member.schema_name or '', primary_key=member.primary_key))
        return sources

    @classmethod
    def rows(cls, item, snapshot):
        rule = snapshot.rule.member_ownership
        root = get_insert_snapshot(item)
        if (root.get('version') != 2 or root.get('database_id') != item.database_id
                or root.get('environment') != snapshot.environment
                or not root.get('datasource_binding_id') or not root.get('primary_key')
                or str(item.data.get(root['primary_key'])) != str(item.primary_value)
                or str(item.data.get(rule.group_field)) != snapshot.document_id
                or str(item.data.get(rule.tenant_field)) != snapshot.tenant):
            cls.reject()
        sources = {source.entity_id: source for source in snapshot.member_sources}
        if set(sources) != set(rule.entity_ids) or len(sources) != len(snapshot.member_sources):
            cls.reject()
        rows = []
        for member in DataFactoryQuerySelector.data_factory_execution_item().filter(
                execution_id=item.execution_id).order_by('id'):
            source = get_insert_snapshot(member)
            if source.get('entity_id') not in sources or str(member.data.get(rule.group_field)) != snapshot.document_id:
                continue
            frozen = sources[source['entity_id']]
            if (member.database_id != item.database_id or member.datasource_binding_id != item.datasource_binding_id
                    or any(source.get(key) != root.get(key) for key in ('version', 'database_id',
                        'database_name', 'environment', 'datasource_binding_id', 'connection_version'))
                    or source.get('table_name') != frozen.table_name
                    or (source.get('schema_name') or '') != frozen.schema_name
                    or source.get('primary_key') != frozen.primary_key
                    or str(member.data.get(frozen.primary_key)) != str(member.primary_value)
                    or str(member.data.get(rule.tenant_field)) != snapshot.tenant):
                cls.reject()
            value = member.data.get(rule.id_field)
            if type(value) not in (str, int) or str(value) in ('', '0') or member.primary_value is None:
                cls.reject()
            rows.append(EsCleanupLineageRow(item_id=member.id, primary_value=str(member.primary_value),
                document_id=str(value)))
        if (not rows or item.id not in {row.item_id for row in rows} or len(rows) > 1000
                or len({row.document_id for row in rows}) != len(rows)):
            cls.reject()
        return rows

    @classmethod
    def matches(cls, source, snapshot):
        rule = snapshot.rule.member_ownership
        values = CleanupLineageService.read(source, rule.collection_path)
        if not snapshot.baseline_absent or not snapshot.member_rows or not isinstance(values, list) or not values:
            return False
        if len(values) > 1000:
            return False
        actual = []
        for member in values:
            identity = CleanupLineageService.read(member, rule.document_id_path)
            tenant = CleanupLineageService.read(member, rule.document_tenant_path)
            group = CleanupLineageService.read(member, rule.document_group_path)
            if (type(identity) not in (str, int) or type(tenant) not in (str, int)
                    or type(group) not in (str, int) or str(tenant) != snapshot.tenant
                    or str(group) != snapshot.document_id):
                return False
            actual.append(str(identity))
        # 同步可能尚未写入所有本轮成员；允许已证明成员的子集，绝不允许混入未知成员。
        return len(actual) == len(set(actual)) and set(actual) <= {row.document_id for row in snapshot.member_rows}

    @classmethod
    def require_sql_absent(cls, item, snapshot):
        from sqlalchemy import MetaData, Table, select
        from src.apps.data_factory.enums.audit import DatasourceAuditStageEnum
        from src.apps.data_factory.services.datasource.datasource import DataFactoryDatasource, DataFactoryDatasourceResolver
        from src.apps.data_factory.services.datasource.datasource_target import DatasourceTargetService
        from src.apps.data_factory.services.sql.factory_sql_execution import DataFactorySqlExecutionService

        # 仅查原SQL绑定和冻结的表；不依赖当前实体配置，也不只检查本轮主键。
        if cls.rows(item, snapshot) != snapshot.member_rows:
            cls.reject()
        DataFactoryDatasourceResolver.require_binding_permission(item.datasource_binding, write=False)
        target = DatasourceTargetService.from_snapshot(item.database, get_insert_snapshot(item))
        engine, managed = DataFactoryDatasource.get_worker_engine(target)
        try:
            with engine.connect() as connection:
                for source in snapshot.member_sources:
                    table = Table(source.table_name, MetaData(), schema=source.schema_name or None,
                        autoload_with=connection)
                    rule = snapshot.rule.member_ownership
                    if rule.group_field not in table.c or rule.tenant_field not in table.c:
                        cls.reject()
                    # 租户+组使用实际业务复合索引；只需证明不存在，不扫描计数全部残留。
                    statement = select(table.c[source.primary_key]).where(
                        table.c[rule.tenant_field] == snapshot.tenant,
                        table.c[rule.group_field] == snapshot.document_id).limit(1)

                    def execute_check():
                        count = int(connection.execute(statement).first() is not None)
                        return count, {'columns': ['residual_exists'],
                            'rows': [{'residual_exists': True}] if count else [],
                            'row_count': count, 'affected_rows': 0}

                    count, _ = DataFactorySqlExecutionService.execute(connection=connection, statement=statement,
                        binding=item.datasource_binding, execution=item.execution, item=item,
                        stage=DatasourceAuditStageEnum.EXTERNAL_CLEANUP.value, callback=execute_check)
                    if count:
                        cls.reject()
        finally:
            if not managed:
                engine.dispose()
