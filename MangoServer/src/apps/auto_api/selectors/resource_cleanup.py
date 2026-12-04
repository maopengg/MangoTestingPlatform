from src.apps.auto_api.models import ApiCaseExecutionResource
from src.apps.auto_api.selectors.case_configuration import ApiCaseConfigurationSelector
from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.schemas.resource_cleanup import ApiResourceProof, parse_resource_proof
from src.apps.user.services.authorization.permission import PermissionMenuService
from src.common.exceptions import RESOURCE_ACCESS_DENIED


class ApiResourceCleanupSelector:
    @staticmethod
    def cleanup_attention_ids():
        from django.db.models import Q
        from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus as State
        return ApiCaseExecutionResource.objects.filter(
            Q(status=State.FAILED.value) | Q(trace__finished_at__isnull=False)
        ).exclude(status__in=[State.PREPARED.value, State.CLEANED.value]).values_list('id', flat=True)

    @staticmethod
    def cleanup_attention_record(resource_id, *, lock=False):
        query = ApiCaseExecutionResource.objects
        if lock:
            query = query.select_for_update()
        return query.select_related('case__project_product__project', 'trace').filter(id=resource_id).first()

    @staticmethod
    def owned_source(trace_id, rule_key, case_id):
        from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus
        return ApiCaseExecutionResource.objects.filter(trace_id=trace_id, case_id=case_id, rule_key=rule_key,
            status=ApiResourceCleanupStatus.OWNED.value).first()

    @staticmethod
    def case_deletion_summary(case_id):
        from django.db.models import Count, Q
        from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus
        return ApiCaseExecutionResource.objects.filter(case_id=case_id).aggregate(
            cleaned=Count('id', filter=Q(status=ApiResourceCleanupStatus.CLEANED.value)),
            unfinished=Count('id', filter=~Q(status=ApiResourceCleanupStatus.CLEANED.value)))

    @staticmethod
    def cleanup_history(resource_id):
        return ApiCaseExecutionResource.objects.filter(id=resource_id).values_list('proof__cleanup_history', flat=True).first() or []

    @staticmethod
    def pending_for_attempt(detail_id, started_at):
        from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus
        if not started_at:
            return []
        return list(ApiCaseExecutionResource.objects.filter(trace__test_suite_detail_id=detail_id,
            trace__started_at__gte=started_at).exclude(status__in=[ApiResourceCleanupStatus.PREPARED.value,
                ApiResourceCleanupStatus.CLEANED.value]).select_related('trace').order_by('id')[:50])

    @staticmethod
    def has_unfinished_for_attempt(detail_id, started_at):
        from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus
        rows = ApiCaseExecutionResource.objects.filter(trace__test_suite_detail_id=detail_id)
        if started_at:
            rows = rows.filter(trace__started_at__gte=started_at)
        return rows.exclude(status__in=[ApiResourceCleanupStatus.PREPARED.value,
                                       ApiResourceCleanupStatus.CLEANED.value]).exists()

    @staticmethod
    def has_unfinished_for_report(suite_id):
        from src.apps.auto_api.enums.resource_cleanup import ApiResourceCleanupStatus
        return ApiCaseExecutionResource.objects.filter(trace__test_suite_id=suite_id).exclude(
            status__in=[ApiResourceCleanupStatus.PREPARED.value, ApiResourceCleanupStatus.CLEANED.value]).exists()

    @staticmethod
    def records(user, case_id):
        if (user is None or 'api.case:read' not in PermissionMenuService.permission_keys_for_user(user)
                or not ApiCaseConfigurationSelector.scoped_cases([case_id], user).exists()):
            raise AutoApiError(RESOURCE_ACCESS_DENIED)
        return ApiCaseExecutionResource.objects.filter(case_id=case_id).select_related('case', 'trace')

    @staticmethod
    def summary(record):
        if record.rule.get('resource_type') == 'redis':
            proof = parse_resource_proof(record.rule, record.proof)
            return {'id': record.id, 'case_id': record.case_id, 'trace_id': record.trace.trace_id,
                    'step_id': record.step_id, 'parameter_id': record.parameter_id, 'test_env': record.test_env,
                    'rule_key': record.rule_key, 'resource_type': 'redis', 'status': record.status,
                    'error_message': record.error_message, 'redis_key': proof.redis_key,
                    'hash_field': proof.hash_field, 'value_digest': proof.value_digest,
                    'redis_verified': proof.verified, 'owner_source': proof.owner_source,
                    'owner_id': proof.owner_id, 'absent_samples': proof.absent_samples,
                    'request_sent': proof.request_sent, 'verification_required': proof.request_sent}
        proof = ApiResourceProof.model_validate(record.proof)
        return {'id': record.id, 'case_id': record.case_id, 'trace_id': record.trace.trace_id,
                'step_id': record.step_id, 'parameter_id': record.parameter_id, 'test_env': record.test_env,
                'rule_key': record.rule_key, 'status': record.status, 'error_message': record.error_message,
                'sql_cleaned': proof.sql_cleaned, 'es_verified': proof.es_verified,
                'creation_rejected': proof.rejection_confirmed,
                'es_verification_required': not (proof.rejection_confirmed and not proof.root),
                'index': proof.index, 'document_id': proof.root.get(record.rule['document_id_field']),
                'unknown_permits_count': len(proof.unknown_permits),
                'version_transition_count': len(proof.version_transitions),
                'original_version': proof.root.get(record.rule.get('version_field', 'version')),
                'current_version': (proof.version_transitions[-1].root_after if proof.version_transitions else proof.root
                                    ).get(record.rule.get('version_field', 'version')),
                'rejection_recovered': proof.rejection_evidence is not None}

    @classmethod
    def results(cls, *, user, case_id, trace_id=None, resource_id=None, page=1, page_size=10):
        page, page_size = max(1, int(page)), max(1, min(100, int(page_size)))
        query = cls.records(user, case_id)
        if trace_id:
            query = query.filter(trace__trace_id=trace_id)
        if resource_id:
            query = query.filter(id=resource_id)
        return {'count': query.count(), 'page': page, 'page_size': page_size,
                'items': [{**cls.summary(row), **({'rule': row.rule, 'snapshot': {
                    key: value for key, value in row.proof.items() if key != 'cleanup_history'}} if resource_id else {})}
                          for row in query.order_by('-id')[(page - 1) * page_size:page * page_size]]}

    @classmethod
    def trace_summary(cls, trace_pk):
        return [cls.summary(row) for row in ApiCaseExecutionResource.objects.filter(
            trace_id=trace_pk).select_related('trace').order_by('id')]
