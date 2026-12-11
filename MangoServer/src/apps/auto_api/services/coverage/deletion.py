from django.db.models import Q

from src.apps.auto_api.enums.module_coverage import ModuleCoverageApiInfoBindingStatus, ModuleCoverageScanStatus
from src.apps.auto_api.exceptions import QUALITY_COVERAGE_INVALID, AutoApiError
from src.apps.auto_api.models import (
    ModuleCoverageCase, ModuleCoverageCaseSnapshot, ModuleCoverageInterfaceSnapshot,
    ModuleCoverageModuleInterface, ModuleCoverageScan,
)


def lock_finished_scans(scans):
    statuses = list(scans.select_for_update().order_by('pk').values_list('status', flat=True))
    if ModuleCoverageScanStatus.UPLOADING in statuses:
        raise AutoApiError(QUALITY_COVERAGE_INVALID, value=('关联覆盖扫描仍在上传，请等待扫描结束后再删除',))


def remove_interface_snapshots(snapshots, *, using):
    ModuleCoverageCaseSnapshot.objects.using(using).filter(interface_snapshot__in=snapshots).update(
        interface_snapshot=None,
    )
    ModuleCoverageScan.objects.using(using).filter(target_interface__in=snapshots).update(target_interface=None)
    snapshots.delete()


def remove_api_info_coverage(api_info_id, *, using):
    interfaces = ModuleCoverageModuleInterface.objects.using(using).filter(api_info_id=api_info_id)
    snapshots = ModuleCoverageInterfaceSnapshot.objects.using(using).filter(api_info_id=api_info_id)
    scans = ModuleCoverageScan.objects.using(using)
    lock_finished_scans(scans.filter(
        Q(pk__in=snapshots.order_by().values('scan_id')) | Q(target_interface__in=snapshots)
        | Q(pk__in=interfaces.order_by().values('last_seen_scan_id')),
    ))
    remove_interface_snapshots(snapshots, using=using)
    interfaces.update(api_info=None, api_info_binding_status=ModuleCoverageApiInfoBindingStatus.UNBOUND,
                      api_info_binding_reason='原接口已删除')


def remove_scope_coverage(*, project_product_id, using, module_id=None):
    scope = {'project_product_id': project_product_id}
    if module_id is not None:
        scope['module_id'] = module_id
    scans = ModuleCoverageScan.objects.using(using)
    cases = ModuleCoverageCase.objects.using(using)
    interfaces = ModuleCoverageModuleInterface.objects.using(using)
    snapshots = ModuleCoverageInterfaceSnapshot.objects.using(using)
    case_snapshots = ModuleCoverageCaseSnapshot.objects.using(using)
    owned_scans = scans.filter(**scope)
    owned_cases = cases.filter(**scope)
    owned_interfaces = interfaces.filter(**scope)
    owned_snapshots = snapshots.filter(**scope)
    owned_case_snapshots = case_snapshots.filter(coverage_case__in=owned_cases)

    lock_finished_scans(scans.filter(project_product_id=project_product_id).filter(
        Q(pk__in=owned_scans.order_by().values('pk')) | Q(target_interface__in=owned_snapshots)
        | Q(pk__in=owned_snapshots.order_by().values('scan_id'))
        | Q(pk__in=owned_case_snapshots.order_by().values('scan_id'))
        | Q(pk__in=owned_cases.order_by().values('last_seen_scan_id'))
        | Q(pk__in=owned_interfaces.order_by().values('last_seen_scan_id')),
    ))
    owned_case_snapshots.delete()
    owned_cases.delete()
    remove_interface_snapshots(owned_snapshots, using=using)
    cases.filter(module_interface__in=owned_interfaces).update(module_interface=None)
    snapshots.filter(module_interface__in=owned_interfaces).update(module_interface=None)
    owned_interfaces.delete()

    # 一个模块扫描可包含其他模块的记录，仍被引用的扫描保留给其余模块。
    if module_id is not None:
        shared = owned_scans.filter(
            Q(first_seen_cases__isnull=False) | Q(last_seen_cases__isnull=False)
            | Q(first_seen_module_interfaces__isnull=False) | Q(last_seen_module_interfaces__isnull=False)
            | Q(case_snapshots__isnull=False) | Q(interface_snapshots__isnull=False),
        ).order_by().values_list('pk', flat=True).distinct()
        owned_scans.filter(pk__in=list(shared)).update(module=None)
    owned_scans.delete()
