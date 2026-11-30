from src.apps.data_factory.models import (
    DataFactoryCaseConfig,
    DataFactoryDatasourceAlias,
    DataFactoryDatasourceBinding,
    DataFactoryEntity,
    DataFactoryEntityStatusLog,
    DataFactoryExecution,
    DataFactoryExecutionItem,
    DataFactoryField,
    DataFactoryTemplate,
    SqlExecutionRecord,
)


class DataFactoryQuerySelector:
    @staticmethod
    def redis_cleanup_owner_items(execution_id, alias, product_id, environment):
        from src.apps.data_factory.enums import DataFactoryExecutionStatusEnum
        return list(DataFactoryExecutionItem.objects.select_related('execution', 'datasource_binding').filter(
            execution_id=execution_id, alias=alias, execution__project_product_id=product_id,
            execution__status=DataFactoryExecutionStatusEnum.SUCCESS.value,
            datasource_binding__environment=environment).order_by('id')[:2])

    @staticmethod
    def cleanup_observation_items(execution_id):
        return DataFactoryExecutionItem.objects.select_related(
            'execution', 'template__entity', 'database', 'datasource_binding',
        ).filter(execution_id=execution_id).order_by('cleanup_order', '-id')

    @staticmethod
    def verified_cleanup_failure_candidates(limit):
        from django.db.models import Exists, OuterRef
        from src.apps.data_factory.enums import DataFactoryCleanupStatusEnum, DataFactoryExecutionStatusEnum
        items = DataFactoryExecutionItem.objects.filter(execution_id=OuterRef('pk'))
        return DataFactoryExecution.objects.filter(
            status=DataFactoryExecutionStatusEnum.SUCCESS.value,
            cleanup_status=DataFactoryCleanupStatusEnum.FAIL.value,
        ).alias(has_items=Exists(items), has_unfinished_items=Exists(items.exclude(
            cleanup_status=DataFactoryCleanupStatusEnum.SUCCESS.value)),
        ).filter(has_items=True, has_unfinished_items=False).order_by('update_time', 'id')[:limit]

    @staticmethod
    def has_unfinished_cleanup_for_details(detail_ids, product_id):
        from django.db.models.fields.json import KeyTransform
        from src.apps.data_factory.constants import CLEANUP_REPORT_CONTEXT_KEY
        from src.apps.data_factory.enums import DataFactoryCleanupStatusEnum
        executions = DataFactoryExecution.objects.alias(
            report_owner=KeyTransform(CLEANUP_REPORT_CONTEXT_KEY, 'context')).filter(
                project_product_id=product_id, report_owner__parent_case_detail_id__in=detail_ids)
        if executions.exclude(cleanup_status__in=[DataFactoryCleanupStatusEnum.SUCCESS.value,
                DataFactoryCleanupStatusEnum.SKIPPED.value]).exists():
            return True
        return DataFactoryExecutionItem.objects.filter(execution_id__in=executions.values('id')).exclude(
            cleanup_status=DataFactoryCleanupStatusEnum.SUCCESS.value).exists()

    @staticmethod
    def resource_cleanup_aliases(ids, product_id):
        return DataFactoryDatasourceAlias.objects.filter(id__in=ids, project_product_id=product_id)

    @staticmethod
    def executions_for_case_attempt(detail_id, attempt):
        from django.db.models.fields.json import KeyTransform
        from src.apps.data_factory.constants import CLEANUP_REPORT_CONTEXT_KEY
        # 键以双下划线开头，不能拼进 Django lookup 路径，否则会被拆成空键。
        return DataFactoryExecution.objects.alias(
            report_owner=KeyTransform(CLEANUP_REPORT_CONTEXT_KEY, 'context')).filter(
            report_owner__parent_case_detail_id=detail_id, report_owner__parent_attempt=attempt)

    @staticmethod
    def performance_target(database_id):
        from src.apps.data_factory.models import Database
        return Database.objects.filter(id=database_id).first()

    @staticmethod
    def database_bindings(database_id, *, user):
        from src.apps.user.services.authorization.permission import PermissionMenuService, ProjectProductScopeService

        queryset = DataFactoryDatasourceBinding.objects.filter(database_id=database_id)
        if user is None:
            return queryset.none()
        if not (PermissionMenuService.is_effective_super_admin(user)
                or ProjectProductScopeService.can_view_all_project_data(user)):
            queryset = queryset.filter(datasource_alias__project_product_id__in=
                                       ProjectProductScopeService.project_product_ids_for_user(user))
        return queryset.values(
            'id', 'environment', 'database_name', 'schema_name', 'redis_db', 'db_c_status', 'db_rud_status',
            'datasource_alias_id',
            'datasource_alias__name', 'datasource_alias__project_product_id',
            'datasource_alias__project_product__name',
            'datasource_alias__project_product__project__name',
        )

    @staticmethod
    def data_factory_case_config():
        return DataFactoryCaseConfig.objects.all()

    @staticmethod
    def data_factory_datasource_alias():
        return DataFactoryDatasourceAlias.objects.all()

    @staticmethod
    def data_factory_datasource_binding():
        return DataFactoryDatasourceBinding.objects.all()

    @staticmethod
    def data_factory_entity():
        return DataFactoryEntity.objects.all()

    @staticmethod
    def data_factory_entity_status_log():
        return DataFactoryEntityStatusLog.objects.all()

    @staticmethod
    def data_factory_execution():
        return DataFactoryExecution.objects.all()

    @staticmethod
    def data_factory_execution_item():
        return DataFactoryExecutionItem.objects.all()

    @staticmethod
    def data_factory_field():
        return DataFactoryField.objects.all()

    @staticmethod
    def data_factory_template():
        return DataFactoryTemplate.objects.all()

    @staticmethod
    def sql_execution_record():
        return SqlExecutionRecord.objects.all()
