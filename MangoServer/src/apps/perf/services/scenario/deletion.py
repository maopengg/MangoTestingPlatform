from src.apps.perf.enums import PerfRunStatusEnum
from src.apps.perf.exceptions import PERF_SCENARIO_DELETE_PERF_NOT_ALLOWED, PerfError
from src.apps.perf.models import PerfBaseline, PerfRun


def delete_scenario_history(scenario_id, *, using):
    runs = PerfRun.objects.using(using)
    locked = list(runs.filter(scenario_id=scenario_id).select_for_update().order_by('pk').values_list('pk', 'status'))
    if any(status not in PerfRunStatusEnum.terminal_values() for _, status in locked):
        raise PerfError(PERF_SCENARIO_DELETE_PERF_NOT_ALLOWED)
    PerfBaseline.objects.using(using).filter(scenario_id=scenario_id).delete()
    runs.filter(pk__in=[pk for pk, _ in locked]).delete()


def detach_finished_module_runs(module_id, *, using):
    # 运行的原模块可与场景现归属不同，保留其他模块场景的运行和基线。
    PerfRun.objects.using(using).filter(
        module_id=module_id, status__in=PerfRunStatusEnum.terminal_values(),
    ).update(module=None)
