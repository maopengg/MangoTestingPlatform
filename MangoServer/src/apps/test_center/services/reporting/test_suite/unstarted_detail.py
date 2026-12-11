from django.db import transaction
from mangotools.enums import TaskEnum

from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum
from src.apps.auto_api.selectors.dispatch_eligibility import ApiDispatchEligibilitySelector
from src.apps.test_center.enums import TestCaseTypeEnum
from src.apps.test_center.models import ExecutionResult, TestSuite, TestSuiteDetails
from src.apps.test_center.selectors.unstarted_detail import UnstartedDetailSelector


class UnstartedDetailService:
    @staticmethod
    def detach_finished_case_versions(case_id):
        details = TestSuiteDetails.objects.filter(api_case_release__api_case_id=case_id)
        ids = list(details.select_for_update().order_by('pk').values_list('pk', flat=True))
        details = details.filter(pk__in=ids)
        if details.filter(status__in=(TaskEnum.STAY_BEGIN.value, TaskEnum.PROCEED.value)).exists():
            return False
        details.update(api_case_release=None)
        return True

    @staticmethod
    def invalid(case_id, *, requires_publication):
        return (not ApiDispatchEligibilitySelector.case_exists(case_id)
                or requires_publication and not ApiDispatchEligibilitySelector.has_publication(case_id))

    @staticmethod
    def requires_publication(detail, suite):
        if suite.tasks_id:
            return True
        # 显式预发布执行不要求已发布；已替换的旧正式修订仍按冻结绑定执行。
        if detail.api_case_release_id:
            return ApiDispatchEligibilitySelector.release_status(detail.api_case_release_id) in (
                ApiCaseReleaseStatusEnum.PUBLISHED.value, ApiCaseReleaseStatusEnum.DEPRECATED.value)
        return False

    @classmethod
    def delete_locked(cls, suite, detail, *, historical=False, reconcile=True):
        """调用方先锁 Case，再锁报告和明细；已领取/有证据的项绝不删除。"""
        if (detail.type != TestCaseTypeEnum.API.value or suite.retained_summary is not None
                or suite.status == TaskEnum.STOPPED.value):
            return False
        if historical:
            if not isinstance(detail.summary_data, dict):
                return False
            meta = (detail.summary_data or {}).get('meta') or {}
            if not isinstance(meta, dict):
                return False
            termination = meta.get('termination') or {}
            if not isinstance(termination, dict):
                return False
            if (detail.status != TaskEnum.FAIL.value or detail.retry != 0
                    or termination.get('type') != 'dispatch_version_unavailable'
                    or termination.get('has_test_result') is not False):
                return False
        elif detail.status != TaskEnum.STAY_BEGIN.value:
            return False
        retired_binding = (detail.api_case_release_id is not None and
            ApiDispatchEligibilitySelector.release_status(detail.api_case_release_id) == ApiCaseReleaseStatusEnum.RETIRED.value)
        if (not (retired_binding or cls.invalid(detail.case_id, requires_publication=cls.requires_publication(detail, suite)))
                or UnstartedDetailSelector.has_execution_evidence(detail)):
            return False
        detail.delete()
        if reconcile:
            cls.reconcile_locked(suite, notify=not historical)
        return True

    @staticmethod
    def reconcile_locked(suite, *, notify=True):
        from src.apps.test_center.services.reporting.test_suite.summary import TestSuiteSummaryService
        from src.apps.task_center.services.scheduling.task_group_execution import ScheduledTaskGroupExecutionService
        details = list(TestSuiteDetails.objects.filter(test_suite_id=suite.id))
        if not details:
            if suite.retained_summary is not None or ExecutionResult.objects.filter(test_suite_id=suite.id).exists():
                return
            ScheduledTaskGroupExecutionService.detach_empty_report(suite.id, notify=notify)
            suite.delete()
            return
        counts = TestSuiteSummaryService.effective_summary_from_rows(details)
        if suite.status == TaskEnum.STOPPED.value:
            return
        if counts['proceed'] or counts['stay_begin']:
            status = TaskEnum.PROCEED.value if counts['proceed'] else TaskEnum.STAY_BEGIN.value
        else:
            # 不继承原报告的粘性失败；从剩余真实明细重新收口。
            status = TestSuiteSummaryService.conclusion_status(TaskEnum.SUCCESS.value, counts, counts['total'])
        changed = suite.status != status
        suite.status = status
        if notify:
            suite.save(update_fields=['status', 'update_time'])
        else:
            # 历史纠正不延长原报告的执行耗时。
            TestSuite.objects.filter(id=suite.id).update(status=status)
        suite_id = suite.id
        terminal = status not in (TaskEnum.STAY_BEGIN.value, TaskEnum.PROCEED.value)
        if terminal:
            transaction.on_commit(lambda: ScheduledTaskGroupExecutionService.reconcile_report(
                suite_id, notify=notify and changed))
            if notify and changed:
                from src.apps.test_center.services.reporting.test_suite.infrastructure import TestSuiteInfrastructureService
                transaction.on_commit(lambda: TestSuiteInfrastructureService.finish_notice(suite_id))

    @classmethod
    def prune_case_locked(cls, case_id, *, deleted=False):
        """取消发布/删除事务内调用；删除 Case 时不再依赖尚未删除的身份判断。"""
        rows = list(TestSuiteDetails.objects.filter(type=TestCaseTypeEnum.API.value, case_id=case_id,
            status=TaskEnum.STAY_BEGIN.value).order_by('test_suite_id', 'id').values_list('id', 'test_suite_id'))
        detail_ids_by_suite = {}
        for detail_id, suite_id in rows:
            detail_ids_by_suite.setdefault(suite_id, []).append(detail_id)
        for suite_id, detail_ids in detail_ids_by_suite.items():
            suite = TestSuite.objects.select_for_update().filter(id=suite_id).first()
            if suite is None or suite.retained_summary is not None or suite.status == TaskEnum.STOPPED.value:
                continue
            removed = False
            for detail in TestSuiteDetails.objects.select_for_update().filter(
                    id__in=detail_ids, status=TaskEnum.STAY_BEGIN.value).order_by('id'):
                if deleted:
                    if not UnstartedDetailSelector.has_execution_evidence(detail):
                        detail.delete()
                        removed = True
                else:
                    removed = cls.delete_locked(suite, detail, reconcile=False) or removed
            if removed:
                cls.reconcile_locked(suite)
