from src.apps.auto_api.selectors.dispatch_eligibility import ApiDispatchEligibilitySelector
from src.apps.data_factory.selectors.execution_audit import ExecutionAuditSelector
from src.apps.test_center.models import ExecutionResult


class UnstartedDetailSelector:
    @staticmethod
    def has_execution_evidence(detail):
        summary = detail.summary_data or {}
        if isinstance(summary, list):
            if summary:
                return True
            summary = {}
        if not isinstance(summary, dict):
            return True
        meta = summary.get('meta') or {}
        if not isinstance(meta, dict):
            return True
        if (detail.push_time is not None or detail.success or detail.fail or detail.warning
                or summary.get('children') or meta.get('dispatch_started_at')
                or meta.get('worker_owner') or meta.get('execution_control')
                or meta.get('retry_confirmation') or meta.get('resource_wait')
                or meta.get('ever_dispatched')):
            return True
        return (ExecutionResult.objects.filter(test_suite_detail_id=detail.id).exists()
                or ApiDispatchEligibilitySelector.has_report_trace(detail.id)
                or ExecutionAuditSelector.has_report_evidence(detail.id, created_at=detail.create_time))
