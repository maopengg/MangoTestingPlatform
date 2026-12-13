from __future__ import annotations

from typing import Literal

from django.db import transaction
from pydantic import StrictBool

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.exceptions.definitions import API_CASE_VERSION_FROZEN
from src.apps.auto_api.selectors.case_version import ApiCaseVersionSelector
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.apps.auto_api.services.api_case.version import ApiCaseVersionService
from src.interfaces.mcp.common import (
    create_dangerous_action_preview,
    current_user,
    fail,
    ok,
)
from ..helpers import (
    _published_api_case_modify_impact,
)


def _version_identity(version):
    return ApiCaseVersionSelector.identity(version.id)


def register_case_revision_tools(mcp):
    @mcp.tool()
    def update_api_case_version_test_point(case_id: int, release_id: int, parameter_id: int,
                                           enabled: StrictBool, expected_update_time: str) -> dict:
        """修正指定版本的场景统计标记；必须显式传布尔值。只影响后续统计，不修改业务配置或历史报告。"""
        parameter = ApiCaseVersionService.set_test_point(
            case_id, release_id, parameter_id, enabled,
            operator_id=current_user().id, expected_update_time=expected_update_time,
        )
        return ok({**ApiCaseVersionSelector.identity(release_id),
                   'parameter_id': parameter.id, 'is_test_point': parameter.is_test_point})

    @mcp.tool()
    def preview_modify_published_api_case_impact(case_id: int) -> dict:
        """预览直接修改已发布 API Case 的影响。已发布 Case 必须先预览并确认后才能调用直接修改类工具。"""
        api_case = ApiQuerySelector.api_case().get(id=case_id)
        confirm_text = f"MODIFY_PUBLISHED_API_CASE:{case_id}:{api_case.name}"
        return ok(
            create_dangerous_action_preview(
                "modify_published_api_case",
                case_id,
                confirm_text,
                _published_api_case_modify_impact(case_id),
            ),
            "已生成修改已发布 API Case 影响预览",
        )

    @mcp.tool()
    def preview_checkout_api_case_revision_impact(case_id: int, release_id: int) -> dict:
        """预览从指定版本恢复为草稿；有预发布候选时须先退回未发布。"""
        version = ApiCaseVersionSelector.versions().filter(pk=release_id, api_case_id=case_id).first()
        if version is None:
            return fail('找不到指定用例版本', 'API_CASE_RELEASE_NOT_FOUND')
        try:
            ApiCaseVersionService.check_checkout_unlocked(case_id)
        except AutoApiError as error:
            if error.code != API_CASE_VERSION_FROZEN.code:
                raise
            return fail('用例存在预发布版本，请先退回未发布，再检出到编辑态', error.error_code)
        return ok({'case_id': case_id, 'release_id': version.id, 'status': version.status,
                   'overwrites_draft': True, 'expected_update_time': version.api_case.update_time.isoformat()})

    @mcp.tool()
    def checkout_api_case_revision_to_editing(case_id: int, release_id: int, expected_update_time: str) -> dict:
        """将指定历史版本复制为草稿，原版本不变。请传预览得到的 expected_update_time。"""
        version = ApiCaseVersionService.checkout_to_editing(
            case_id, release_id, operator_id=current_user().id, expected_update_time=expected_update_time,
        )
        return ok(_version_identity(version))

    @mcp.tool()
    def create_api_case_revision_from_current(case_id: int, expected_update_time: str) -> dict:
        """冻结当前草稿，返回唯一 release_id；不会发布。提交预发布前必须完整执行该版本并通过。"""
        with transaction.atomic():
            case = ApiCaseVersionService.lock_case(case_id)
            ApiCaseVersionService.check_expected(case, expected_update_time)
            version = ApiCaseVersionService.freeze(case_id, operator_id=current_user().id)
        return ok(_version_identity(version))

    @mcp.tool()
    def update_api_case_publication_status(
            case_id: int,
            target_status: Literal['prepublished', 'published', 'unpublished'],
            expected_update_time: str,
            release_id: int | None = None,
    ) -> dict:
        """流转 API Case 发布状态。

        prepublished：传完整执行通过的冻结版本 release_id；服务端核验执行证据和草稿配置一致。
        AI 提交前必须核对写操作的失败安全清理，不得用单场景调试通过替代完整验证。
        published：项目产品负责人通过当前候选；原正式版本转为历史。候选的 release_id 保持不变。
        unpublished：退回当前预发布候选，保留其执行记录，不取消已有正式版本。
        """
        with transaction.atomic():
            case = ApiCaseVersionService.lock_case(case_id)
            ApiCaseVersionService.check_expected(case, expected_update_time)
            operator_id = current_user().id
            if target_status == 'prepublished':
                if release_id is None:
                    return fail('提交预发布时必须提供 release_id', 'API_CASE_RELEASE_REQUIRED')
                version = ApiCaseVersionService.submit_prepublication(
                    case_id, release_id, operator_id=operator_id, expected_update_time=expected_update_time)
            elif target_status == 'published':
                version = ApiCaseVersionService.approve_prepublication(case_id, operator_id=operator_id)
            else:
                version = ApiCaseVersionService.revert_prepublication(case_id, operator_id=operator_id)
        return ok(_version_identity(version))

    @mcp.tool()
    def unpublish_api_case_revision(case_id: int, release_id: int, expected_update_time: str) -> dict:
        """取消指定的当前正式版本。保留历史报告、配置与执行结果。"""
        with transaction.atomic():
            case = ApiCaseVersionService.lock_case(case_id)
            ApiCaseVersionService.check_expected(case, expected_update_time)
            version = ApiCaseVersionService.unpublish(case_id, release_id, operator_id=current_user().id)
        return ok(_version_identity(version))
