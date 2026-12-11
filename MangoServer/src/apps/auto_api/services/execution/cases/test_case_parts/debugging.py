# -*- coding: utf-8 -*-
# @Project: 芒果测试平台
# @Description:
# @Time   : 2023-12-11 16:16
# @Author : 毛鹏

from mangotools.enums import StatusEnum
from mangotools.enums import TaskEnum
from mangotools.exceptions import MangoToolsError

from src.apps.auto_api.enums.execution_trace import ApiCaseTraceSourceType, ApiCaseTraceStepType
from src.apps.auto_api.exceptions import API_CASE_STEP_NOT_FOUND, AutoApiError
from src.apps.auto_api.schemas.recovery import is_recovery_step
from src.apps.auto_api.schemas.execution import (
    ApiCaseExecutionResult,
)
from src.common.exceptions import MangoServerError
from src.common.logging import log
from src.apps.auto_api.services.execution.cases.step_debug import ApiCaseStepDebugContextService, ApiCaseStepDebugState
from src.apps.test_center.services.results.execution_result import ExecutionResultService


class ApiTestCaseDebuggingMixin:
    def _debug_step_with_state(self, state: ApiCaseStepDebugState) -> ApiCaseExecutionResult:
        step = next((item for item in self.version_aggregate.steps if item.id == state.step.id), None)
        if step is None:
            raise AutoApiError(API_CASE_STEP_NOT_FOUND)
        self.debug_context_state = state
        self.execution_context_id = state.context_id
        self.api_case_result.execution_context_id = state.context_id
        self.current_step_execution_context = state.execution_context(
            test_env=self.test_env,
            user_id=self.user_id,
            trace_id=self.api_case_result.trace_id,
        )
        self.trace_recorder.update_metadata(self.api_case.name, {'case_detailed_id': step.id})

        context_step = self.trace_recorder.start_step(
            ApiCaseTraceStepType.GLOBAL_VARIABLES,
            '初始化单步调试上下文',
            {
                'case_detailed_id': step.id,
                'case_sort': step.case_sort,
                'context_id': state.context_id,
                'context_source': state.context_source,
                'restored_from_step_id': state.restored_from_step_id,
                'restored_cache_keys': list(state.cache_data.keys()),
                'restored_data_factory_cache_keys': list(state.data_factory_cache_data.keys()),
            },
        )
        try:
            self.test_setup.init_test_object(self.api_case.project_product_id, self.test_env)
            self.test_setup.init_public(
                self.api_case.project_product_id,
                self.test_env,
                self.api_case.front_public,
                self.api_case.front_auth_config,
            )
            if state.run_case_front:
                self.case_base.case_front_main()
            else:
                self.case_base.init_headers()
                ApiCaseStepDebugContextService.restore_cache(self.test_setup.test_data, state)
            self.trace_recorder.finish_step(context_step, {
                'context_id': state.context_id,
                'snapshot_id': state.snapshot_id,
                'restored_cache_count': len(state.cache_data),
                'restored_data_factory_cache_count': len(state.data_factory_cache_data),
            })
            if is_recovery_step(step):
                errors = self.run_recovery_steps([step])
                self.annotate_recovery_results()
                result = (StatusEnum.FAIL.value, '；'.join(errors)) if errors else None
            else:
                result = self.detailed_parameter(step)
            if result:
                self.api_case_result.status = result[0]
                self.api_case_result.error_message = result[1] if len(result) > 1 else None
            else:
                self.api_case_result.status = StatusEnum.SUCCESS.value
                self.api_case_result.error_message = None
        except (MangoToolsError, MangoServerError) as error:
            if context_step and context_step.status == TaskEnum.PROCEED.value:
                self.trace_recorder.fail_step(context_step, error.msg)
            self.api_case_result.status = StatusEnum.FAIL.value
            self.api_case_result.error_message = error.msg
        except Exception as error:
            if context_step and context_step.status == TaskEnum.PROCEED.value:
                self.trace_recorder.fail_step(context_step, str(error))
            message = f'API单步调试过程中发生异常：{error}'
            log.api.error(message)
            self.api_case_result.status = StatusEnum.FAIL.value
            self.api_case_result.error_message = message
        finally:
            try:
                self.test_setup.close_downloads()
            finally:
                self.test_setup.close_mcp_sessions()
                self.test_setup.close_grpc_channels()
                self.test_setup.close_db_connections()

        result = ExecutionResultService.save_result(
            source_type=(ExecutionResultService.SOURCE_MCP if self.trace_source_type == ApiCaseTraceSourceType.MCP
                         else ExecutionResultService.SOURCE_PAGE),
            target_type=ExecutionResultService.TARGET_API_CASE_STEP,
            target_id=step.id,
            release_id=step.release_id,
            test_env=self.test_env,
            trigger_user_id=self.user_id,
            trace_id=self.api_case_result.trace_id,
            result_data=self.api_case_result.model_dump(),
        )
        trace_summary = {
            'status': self.api_case_result.status,
            'steps_count': len(self.api_case_result.steps),
            'context_id': state.context_id,
            'snapshot_id': state.snapshot_id,
            'case_detailed_id': step.id,
            'execution_result_id': result.id,
        }
        if self.api_case_result.status == StatusEnum.SUCCESS.value:
            self.trace_recorder.finish_trace(trace_summary)
        else:
            self.trace_recorder.fail_trace(self.api_case_result.error_message, trace_summary)
        return self.api_case_result

    def debug_context_payload(self) -> dict:
        state = self.debug_context_state
        if state is None:
            return {}
        return {
            'context_id': state.context_id,
            'snapshot_id': state.snapshot_id,
            'parent_snapshot_id': state.parent_snapshot_id,
            'context_source': state.context_source,
            'restored_from_step_id': state.restored_from_step_id,
            'restored_from_step_name': state.restored_from_step_name,
            'restored_cache_keys': list(state.cache_data.keys()),
            'restored_data_factory_cache_keys': list(state.data_factory_cache_data.keys()),
        }
