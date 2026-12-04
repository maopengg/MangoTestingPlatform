from django.db.models import Q

from src.apps.auto_api.enums.module_coverage import (
    ModuleCoverageApiInfoBindingStatus,
    ModuleCoverageCaseStatus,
    ModuleCoverageScanStatus,
    ModuleCoverageSyncAction,
)
from src.apps.auto_api.exceptions import (
    AutoApiError,
    QUALITY_COVERAGE_TASK_STATUS_NOT_ALLOWED,
)
from src.apps.auto_api.presenters import format_module_coverage_case, format_module_coverage_case_snapshot, \
    format_module_coverage_interface, format_module_coverage_interface_snapshot, format_module_coverage_scan
from src.apps.auto_api.schemas.module_coverage import ModuleCoverageCaseUploadItem, ModuleCoverageInterfaceUploadItem
from src.apps.auto_api.selectors.querysets import ApiQuerySelector
from src.apps.auto_api.services.coverage.module_coverage import ModuleCoverageService
from src.apps.auto_api.services.coverage.module_coverage_diff import build_structured_diff
from src.apps.test_center.services.project.product_module import ProductModuleService
from src.interfaces.mcp.common import current_user, ok, paginate_list, paginate_queryset


def register_module_coverage_tools(mcp):
    @mcp.tool()
    def create_module_coverage_scan(
            project_product_id: int,
            repository_key: str,
            repository_name: str,
            branch: str,
            commit_sha: str,
            idempotency_key: str,
            expected_case_count: int,
            expected_interface_count: int,
            module_id: int | None = None,
            scan_mode: str = "full",
            scope_type: str = "module",
            target_interface_id: int | None = None,
            include_descendants: bool = False,
            base_commit_sha: str | None = None,
            test_env: int | None = None,
            skill_version: str = "1",
            schema_version: int = 4,
            inventory_only: bool = False,
    ) -> dict:
        """按模块盘点接口：scope_type=module、module_id必填、inventory_only=true、expected_case_count=0，允许省略链路及Case。扫描范围可选父模块，但上传接口、场景必须指定范围内三级模块；project兼容无模块盘点。默认false执行完整链路分析。

        skill_version 只填写简短版本号，最多 64 个字符，缺省为 "1"。不要传入 Skill 正文或长说明。
        """
        scan = ModuleCoverageService.create_scan({
            "project_product_id": project_product_id,
            "module_id": module_id,
            "repository_key": repository_key,
            "repository_name": repository_name,
            "branch": branch,
            "commit_sha": commit_sha,
            "idempotency_key": idempotency_key,
            "expected_case_count": expected_case_count,
            "expected_interface_count": expected_interface_count,
            "scan_mode": scan_mode,
            "scope_type": scope_type,
            "target_interface_id": target_interface_id,
            "include_descendants": include_descendants,
            "base_commit_sha": base_commit_sha,
            "test_env": test_env,
            "skill_version": skill_version,
            "schema_version": schema_version,
            "inventory_only": inventory_only,
        }, current_user().id)
        return ok(format_module_coverage_scan(scan), "模块覆盖扫描已创建")

    @mcp.tool()
    def batch_upsert_module_coverage_interfaces(scan_id: int, items: list[ModuleCoverageInterfaceUploadItem]) -> dict:
        """分批上传覆盖证据，payload 只绑定 api_info_id，不绑定接口修订或发布版本。

        先通过接口管理核实 ApiInfo 身份；缺失时仅在获授权后创建，不要求生成修订或发布。
        覆盖上传不接受 interface_name、method、url；展示从 ApiInfo 当前配置读取。module_id 表示消费模块，
        不修改 ApiInfo 的归属模块。inventory_only 可省略 Mermaid/节点/Case，完整分析仍需调用图。
        """
        normalized_items = [
            item.model_dump(mode="json") if isinstance(item, ModuleCoverageInterfaceUploadItem) else item
            for item in items
        ]
        return ok(ModuleCoverageService.upload_interfaces(scan_id, normalized_items), "扫描接口已接收")

    @mcp.tool()
    def batch_upsert_module_coverage_cases(
            scan_id: int,
            items: list[ModuleCoverageCaseUploadItem],
    ) -> dict:
        """分批上传 Case。先上传接口；payload 仅引用 interface_source_key，不传名称、method 或 url。

        已绑定场景在 item 顶层传 api_case_id 和 api_case_revision_id。

        同产品跨模块复用使用已有 Case ID 和精确修订 ID，按接口身份核验修订中的目标步骤、
        正式Owner/Consumer及本消费场景自己的场景/断言/覆盖路径证据，无需额外填写步骤ID。
        不移动Case、不复制Owner完成状态。历史原绑定可保留；平台不会猜测最新修订。
        deferred 场景在 payload.remark 同时填写暂不处理原因和重新启用条件。
        """
        normalized_items = [
            item.model_dump(mode="json") if isinstance(item, ModuleCoverageCaseUploadItem) else item
            for item in items
        ]
        return ok(ModuleCoverageService.upload_cases(scan_id, normalized_items), "扫描 Case 已接收")

    @mcp.tool()
    def get_module_coverage_scan_validation(scan_id: int) -> dict:
        """完成前核对数量与范围；inventory_only模块清单无需链路即可生效。完整分析仍校验路径及链路，valid_with_gaps仅允许审计关闭。"""
        return ok(ModuleCoverageService.validation(ApiQuerySelector.module_coverage_scan().get(id=scan_id)))

    @mcp.tool()
    def get_module_coverage_scan_upload_status(
            scan_id: int,
            page: int = 1,
            page_size: int = 100,
    ) -> dict:
        """分页查询已接收的 source_key，用于断点续传。"""
        scan = ApiQuerySelector.module_coverage_scan().get(id=scan_id)
        return ok(ModuleCoverageService.upload_status(scan, page, page_size))

    @mcp.tool()
    def get_module_coverage_scan(scan_id: int) -> dict:
        """查询一次模块扫描及其新增、修改、未变化、移除统计。"""
        queryset = ApiQuerySelector.module_coverage_scan().select_related("project_product", "project_product__project",
                                                                          "module")
        scan = ProductModuleService.with_full_paths(queryset, "module").get(id=scan_id)
        data = format_module_coverage_scan(scan)
        data["upload_status"] = ModuleCoverageService.upload_status(scan)
        return ok(data)

    @mcp.tool()
    def update_module_coverage_scan(
            scan_id: int,
            status: str = "completed",
            confirm_scope_reduction: bool = False,
    ) -> dict:
        """completed 应用校验通过的模块接口清单或完整分析；纯盘点不移除历史Case/接口、不算完整链路扫描。completed_with_gaps仅关闭分析审计。"""
        scan = ApiQuerySelector.module_coverage_scan().get(id=scan_id)
        if status == ModuleCoverageScanStatus.COMPLETED:
            scan = ModuleCoverageService.complete_scan(scan_id, confirm_scope_reduction)
        elif status == ModuleCoverageScanStatus.COMPLETED_WITH_GAPS:
            scan = ModuleCoverageService.complete_scan_with_gaps(scan_id)
        elif status == ModuleCoverageScanStatus.CANCELLED and scan.status == ModuleCoverageScanStatus.UPLOADING:
            scan.status = ModuleCoverageScanStatus.CANCELLED
            scan.save(update_fields=["status", "update_time"])
        else:
            raise AutoApiError(QUALITY_COVERAGE_TASK_STATUS_NOT_ALLOWED, value=(scan.status, status))
        return ok(format_module_coverage_scan(scan), "扫描状态已更新")

    @mcp.tool()
    def list_module_coverage_scans(
            project_product_id: int,
            module_id: int | None = None,
            status: str | None = None,
            scope_type: str | None = None,
            repository_key: str | None = None,
            branch: str | None = None,
            commit_sha: str | None = None,
            page: int = 1,
            page_size: int = 10,
    ) -> dict:
        """分页查询API自动化下的模块覆盖扫描。"""
        queryset = ApiQuerySelector.module_coverage_scan().select_related(
            "project_product", "project_product__project", "module", "target_interface",
        ).filter(project_product_id=project_product_id)
        queryset = ProductModuleService.with_full_paths(queryset, "module")
        if module_id is not None:
            queryset = queryset.filter(module_id=module_id)
        if status:
            queryset = queryset.filter(status=status)
        if scope_type:
            queryset = queryset.filter(scope_type=scope_type)
        if repository_key:
            queryset = queryset.filter(repository_key=repository_key)
        if branch:
            queryset = queryset.filter(branch=branch)
        if commit_sha:
            queryset = queryset.filter(commit_sha=commit_sha)
        rows, count, page, page_size = paginate_queryset(queryset, page, page_size)
        return ok({
            "items": format_module_coverage_scan(rows, many=True),
            "count": count,
            "page": page,
            "page_size": page_size,
        })

    @mcp.tool()
    def list_module_coverage_cases(
            project_product_id: int,
            module_id: int | None = None,
            status: str | None = None,
            name: str | None = None,
            interface_name: str | None = None,
            repository_key: str | None = None,
            branch: str | None = None,
            change_status: str | None = None,
            coverage_validity: str | None = None,
            scenario_layer: int | None = None,
            scenario_type: int | None = None,
            scenario_tag: str | None = None,
            include_removed: bool = False,
            page: int = 1,
            page_size: int = 10,
    ) -> dict:
        """分页查询模块覆盖 Case；可按测试层级、验证类型、执行场景、扫描变更等条件过滤。"""
        queryset = ApiQuerySelector.module_coverage_case().filter(
            project_product_id=project_product_id,
            current_snapshot__isnull=False,
        ).select_related(
            "project_product", "project_product__project", "module", "api_case",
            "api_case_revision", "last_seen_scan", "current_snapshot",
            "last_reviewed_scan",
        )
        queryset = ProductModuleService.with_full_paths(queryset, "module")
        if module_id is not None:
            queryset = queryset.filter(module_id=module_id)
        if not include_removed and change_status != ModuleCoverageCaseStatus.REMOVED:
            queryset = queryset.filter(removed_at__isnull=True)
        if status:
            queryset = queryset.filter(status=status)
        if name:
            queryset = queryset.filter(name__icontains=name)
        if interface_name:
            queryset = queryset.filter(current_snapshot__interface_snapshot__api_info__name__icontains=interface_name)
        if repository_key:
            queryset = queryset.filter(repository_key=repository_key)
        if branch:
            queryset = queryset.filter(branch=branch)
        if change_status == ModuleCoverageCaseStatus.REMOVED:
            queryset = queryset.filter(removed_at__isnull=False)
        elif change_status in ModuleCoverageSyncAction.values:
            queryset = queryset.filter(
                removed_at__isnull=True,
                current_snapshot__sync_action=change_status,
            )
        if coverage_validity:
            queryset = queryset.filter(coverage_validity=coverage_validity)
        if scenario_layer is not None:
            queryset = queryset.filter(scenario_layer=scenario_layer)
        if scenario_type is not None:
            queryset = queryset.filter(scenario_type=scenario_type)
        if scenario_tag:
            queryset = queryset.filter(scenario_tags__contains=[scenario_tag])
        rows, count, page, page_size = paginate_queryset(queryset, page, page_size)
        return ok({
            "items": format_module_coverage_case(rows, many=True),
            "count": count,
            "page": page,
            "page_size": page_size,
        })

    @mcp.tool()
    def list_module_coverage_interfaces(
            project_product_id: int,
            module_id: int | None = None,
            repository_key: str | None = None,
            branch: str | None = None,
            name: str | None = None,
            resolution_status: str | None = None,
            api_info_binding_status: str | None = None,
            include_removed: bool = False,
            coverage_policy: str | None = None,
            resolution_statuses: list[str] | None = None,
            coverage_statuses: list[str] | None = None,
            analysis_statuses: list[str] | None = None,
            methods: list[str] | None = None,
            sync_actions: list[str] | None = None,
            coverage_reason: str | None = None,
            api_info_id: int | None = None,
            page: int = 1,
            page_size: int = 20,
    ) -> dict:
        """按稳定接口身份分页查询，先筛选再分页。analysis_statuses多选completed(已分析)/pending(待分析)/review(版本待复核)/gap(分析不完整)/deferred(暂缓分析)/excluded(已排除)，与接口分析图同口径。analysis_reason说明实际原因，analysis_commit_sha/latest_inventory_commit_sha提供版本对照；状态自动计算，不能手改。仅有图、没有完整场景不算已分析。支持链路、覆盖、方法、变更及ApiInfo筛选。coverage_policy为included/deferred/excluded；后两者仅盘点，不生成图或Case，仅excluded排除分母。"""
        queryset = ApiQuerySelector.module_coverage_interface_snapshot().filter(
            project_product_id=project_product_id,
        ).select_related(
            "project_product", "project_product__project", "module", "scan",
            "api_info", "api_info__module", "api_info__http_config", "module_interface",
        )
        if module_id is not None:
            queryset = queryset.filter(module_id=module_id)
        if repository_key:
            queryset = queryset.filter(repository_key=repository_key)
        if branch:
            queryset = queryset.filter(branch=branch)
        queryset = ProductModuleService.with_full_paths(queryset, "module")
        queryset = ProductModuleService.with_full_paths(queryset, "api_info__module")
        if name:
            queryset = ApiQuerySelector.with_coverage_request_definition(queryset).filter(
                Q(api_info__name__icontains=name) | Q(definition_url__icontains=name),
            )
        if api_info_binding_status in ModuleCoverageApiInfoBindingStatus.values:
            queryset = queryset.filter(api_info_binding_status=api_info_binding_status)
        data = ModuleCoverageService.interface_page(
            queryset,
            page,
            page_size,
            include_removed,
            resolution_status,
            coverage_policy,
            resolution_statuses=resolution_statuses,
            coverage_statuses=coverage_statuses,
            analysis_statuses=analysis_statuses,
            methods=methods,
            sync_actions=sync_actions,
            coverage_reason=coverage_reason,
            api_info_id=api_info_id,
        )
        data["items"] = format_module_coverage_interface(data["items"], many=True)
        return ok(data)

    @mcp.tool()
    def update_module_coverage_interface_policy(
            coverage_interface_id: int, policy: str, reason: str = "",
    ) -> dict:
        """设置覆盖策略included(纳入)/deferred(暂不处理)/excluded(排除)。后两者必填原因。按产品、模块、仓库、分支持久生效，不删除真实资产或历史，也不改自动计算的覆盖进度；扫描不会自动恢复。"""
        return ok(ModuleCoverageService.update_interface_policy(
            [coverage_interface_id], policy, reason, current_user().id,
        ), "接口覆盖策略已更新")

    @mcp.tool()
    def get_module_coverage_interface(
            coverage_interface_id: int,
            case_page: int = 1,
            case_page_size: int = 10,
    ) -> dict:
        """按当前接口快照ID查询调用全景图、ApiInfo绑定及场景Case。"""
        coverage_interface = ModuleCoverageService.get_current_interface_snapshot(coverage_interface_id)
        return ok(ModuleCoverageService.interface_detail(
            coverage_interface,
            None,
            case_page,
            case_page_size,
        ))

    @mcp.tool()
    def preview_module_coverage_interface_binding(
            coverage_interface_id: int,
            api_info_id: int,
    ) -> dict:
        """预览已完成扫描的ApiInfo绑定修正；只校验变更，不改历史快照、Consumer或ApiInfo Owner。"""
        return ok(ModuleCoverageService.preview_interface_binding_correction(
            coverage_interface_id,
            api_info_id,
        ))

    @mcp.tool()
    def update_module_coverage_interface_binding(
            coverage_interface_id: int,
            api_info_id: int,
    ) -> dict:
        """通过新的单接口增量快照修正ApiInfo绑定；历史快照只读，重试不会重复生成快照。"""
        return ok(ModuleCoverageService.update_interface_binding(
            coverage_interface_id,
            api_info_id,
            current_user().id,
        ), "ApiInfo绑定已通过增量快照修正")

    @mcp.tool()
    def list_module_coverage_interface_snapshots(
            coverage_interface_id: int,
            page: int = 1,
            page_size: int = 10,
    ) -> dict:
        """分页查询同一稳定接口身份的历次扫描快照。"""
        current = ApiQuerySelector.module_coverage_interface_snapshot().get(id=coverage_interface_id)
        queryset = ApiQuerySelector.module_coverage_interface_snapshot().filter(
            project_product_id=current.project_product_id,
            module_id=current.module_id,
            repository_key=current.repository_key,
            branch=current.branch,
            source_key_hash=current.source_key_hash,
        ).select_related("scan", "module", "api_info", "api_info__http_config").order_by("-id")
        rows, count, page, page_size = paginate_queryset(queryset, page, page_size)
        return ok({
            "items": format_module_coverage_interface_snapshot(rows, many=True),
            "count": count,
            "page": page,
            "page_size": page_size,
        })

    @mcp.tool()
    def get_module_coverage_interface_diff(
            coverage_interface_id: int,
            current_snapshot_id: int | None = None,
            previous_snapshot_id: int | None = None,
    ) -> dict:
        """比较同一稳定接口身份的两个快照，返回原始快照和字段级结构化差异。"""
        current = ApiQuerySelector.module_coverage_interface_snapshot().get(id=coverage_interface_id)
        queryset = ApiQuerySelector.module_coverage_interface_snapshot().filter(
            project_product_id=current.project_product_id,
            module_id=current.module_id,
            repository_key=current.repository_key,
            branch=current.branch,
            source_key_hash=current.source_key_hash,
        ).select_related("scan")
        if current_snapshot_id and previous_snapshot_id:
            row_map = {row.id: row for row in queryset.filter(
                id__in=[current_snapshot_id, previous_snapshot_id],
            )}
            rows = [row_map.get(current_snapshot_id), row_map.get(previous_snapshot_id)]
        else:
            rows = list(queryset.order_by("-id")[:2])
        current_data = (
            format_module_coverage_interface_snapshot(rows[0])
            if rows and rows[0] else None
        )
        previous_data = (
            format_module_coverage_interface_snapshot(rows[1])
            if len(rows) > 1 and rows[1] else None
        )
        return ok({
            "current": current_data,
            "previous": previous_data,
            "diff": build_structured_diff(current_data, previous_data),
        })

    @mcp.tool()
    def list_module_coverage_interface_cases(
            coverage_interface_id: int,
            include_removed: bool = False,
            page: int = 1,
            page_size: int = 10,
    ) -> dict:
        """分页查询同一稳定接口身份下的扫描Case和ApiCase绑定。"""
        current = ApiQuerySelector.module_coverage_interface_snapshot().get(id=coverage_interface_id)
        queryset = ApiQuerySelector.module_coverage_case().filter(current_snapshot__isnull=False)
        if current.module_interface_id:
            queryset = queryset.filter(module_interface_id=current.module_interface_id)
        else:
            queryset = queryset.filter(
                project_product_id=current.project_product_id,
                module_id=current.module_id,
                repository_key=current.repository_key,
                branch=current.branch,
                interface_source_key_hash=current.source_key_hash,
            )
        queryset = queryset.select_related(
            "project_product", "project_product__project", "module", "api_case",
            "api_case_revision", "last_seen_scan", "current_snapshot", "module_interface",
        )
        if not include_removed:
            queryset = queryset.filter(removed_at__isnull=True)
        queryset = ProductModuleService.with_full_paths(queryset, "module")
        rows, count, page, page_size = paginate_queryset(queryset, page, page_size)
        return ok({
            "items": format_module_coverage_case(rows, many=True),
            "count": count,
            "page": page,
            "page_size": page_size,
        })

    @mcp.tool()
    def get_module_coverage_case(coverage_case_id: int) -> dict:
        """查询 Case 台账、测试场景、核心断言、代码证据、接口引用、覆盖路径和 ApiCase 绑定。"""
        queryset = ApiQuerySelector.module_coverage_case().filter(current_snapshot__isnull=False).select_related(
            "project_product", "project_product__project", "module", "api_case",
            "api_case_revision", "last_seen_scan", "current_snapshot",
        )
        item = ProductModuleService.with_full_paths(queryset, "module").get(id=coverage_case_id)
        data = format_module_coverage_case(item)
        data["current_snapshot_detail"] = format_module_coverage_case_snapshot(item.current_snapshot)
        return ok(data)

    @mcp.tool()
    def list_module_coverage_case_snapshots(
            coverage_case_id: int,
            page: int = 1,
            page_size: int = 10,
    ) -> dict:
        """分页查询一个模块覆盖 Case 的历次扫描快照。"""
        queryset = ApiQuerySelector.module_coverage_case_snapshot().filter(
            coverage_case_id=coverage_case_id,
        ).select_related("scan", "api_case", "api_case_revision").order_by("-id")
        rows, count, page, page_size = paginate_queryset(queryset, page, page_size)
        return ok({
            "items": format_module_coverage_case_snapshot(rows, many=True),
            "count": count,
            "page": page,
            "page_size": page_size,
        })

    @mcp.tool()
    def get_module_coverage_case_flow(coverage_case_id: int) -> dict:
        """查询 Case 所属接口的 Mermaid 全景图，以及该 Case 需要高亮的覆盖节点和分支。"""
        item = ApiQuerySelector.module_coverage_case().select_related(
            "current_snapshot",
        ).get(id=coverage_case_id)
        return ok(ModuleCoverageService.case_flow(item))

    @mcp.tool()
    def get_module_coverage_case_diff(coverage_case_id: int) -> dict:
        """查询 Case 最近两次快照，返回原始快照和字段级结构化差异。"""
        rows = list(ApiQuerySelector.module_coverage_case_snapshot().filter(
            coverage_case_id=coverage_case_id,
        ).select_related("scan", "api_case", "api_case_revision").order_by("-id")[:2])
        current_data = format_module_coverage_case_snapshot(rows[0]) if rows else None
        previous_data = format_module_coverage_case_snapshot(rows[1]) if len(rows) > 1 else None
        return ok({
            "current": current_data,
            "previous": previous_data,
            "diff": build_structured_diff(current_data, previous_data),
        })

    @mcp.tool()
    def update_module_coverage_case_binding(coverage_case_id: int, api_case_id: int,
                                          api_case_revision_id: int | None = None) -> dict:
        """绑定同产品既有ApiCase，不移动Case或更改其他模块绑定。

        同模块也必须实际调用覆盖目标ApiInfo：指定修订检查冻结步骤，未指定时检查编辑态及最终选取修订。
        跨模块新增/更换复用必填 api_case_revision_id；平台按接口身份核验精确修订中的目标步骤。
        同一接口允许多次调用并共同覆盖，逐个校验冻结接口身份，无需指定步骤或场景参数。
        须有正式Owner/Consumer关系和本消费模块独立上传且有效的场景/断言/覆盖路径，不继承Owner完成状态。
        原历史绑定可不传新字段以保留冻结修订；无精确修订时不能自动选择最新版本。
        """
        item = ModuleCoverageService.bind_api_case(coverage_case_id, api_case_id=api_case_id,
            api_case_revision_id=api_case_revision_id)
        return ok(format_module_coverage_case(item), "ApiCase 绑定已更新")

    @mcp.tool()
    def batch_archive_module_coverage_cases(coverage_case_ids: list[int]) -> dict:
        """归档覆盖 Case，不删除真实 ApiCase。"""
        count = ModuleCoverageService.archive_cases(coverage_case_ids)
        return ok({"archived": count}, "扫描 Case 已归档")

    @mcp.tool()
    def get_module_coverage_metrics(
            project_product_id: int | None = None,
            module_id: int | None = None,
            repository_key: str | None = None,
            branch: str | None = None,
            project_id: int | None = None,
            page: int = 1,
            page_size: int = 10,
    ) -> dict:
        """分析一个项目或产品的自动化覆盖完成率、未完成模块和主要缺口。

        当用户询问“这个项目/产品完成了多少、哪些模块还没完成、接口是否已录入、
        Case 覆盖得怎么样”时使用。只读统计，不执行 Case，也不修改覆盖状态。

        范围：project_id 是项目ID（汇总其下可见产品），project_product_id 是产品ID；
        同传取交集，均不传查账号可见范围。module_id 限定模块及子模块的覆盖概览。
        repository_key/branch 限定代码基线，不传则聚合；不能将聚合结果冒充单一分支结论。

        AI 分析优先读取与页面同口径的 overview，而非顶层兼容旧指标：
        - project_scan_summary：全部三级模块的已完整扫描/未完整扫描数量、scan_completion_rate；
          与其余概览指标一样随 module_id 限定模块及后代，纯接口盘点不算完整链路扫描。
        - project_inventory_summary：①模块接口盘点进度，inventoried_count/leaf_count与inventory_rate；
          完整模块清单生效且各仓库/分支版本匹配为已盘点，包含inventory_only，不要求图或Case；
          inventory_review_count为已有完整基线但后续生效版本不同，非从未盘点，不计完成分子；
          uninventoried_count为缺少完整基线。modules.inventory_status为completed/review/pending，
          inventory_reason说明原因，inventory_scan_ids保留原基线；复核完整清单后重新上传生效即可，勿重建Case或绑定。
        - summary.analysis_rate：②接口业务图和场景分析进度；analyzed_interface_count、pending_analysis_count、
          analysis_review_count、analysis_gap_count、deferred_analysis_count分别为已分析/待分析/版本待复核/分析不完整/暂缓，排除项不进分母；版本待复核不等于未扫描。
        - summary.binding_rate：接口录入比例；bound_count/interface_count 为正确绑定 ApiInfo 数/接口数。
        - summary.interface_coverage_rate：接口覆盖率；当前接口分析完成且全部目标场景有效完成才算已覆盖；
          分析未完成但已有有效自动化成果计为部分覆盖，保留Case及绑定，不计入完整覆盖分子；
          同时返回已覆盖、部分覆盖、未覆盖、暂不处理及已排除数量。
        - summary.automation_rate：目标 Case 场景完成率；completed_count/target_count；
          incomplete_case_count 为未完成数，deferred_count 为暂不处理数。
        - modules：仅三级模块的分页进度（items/count/page/page_size，默认10条）；
          一级二级用于范围筛选。完整排名须翻完各页；summary 保留历史父模块资产，不以三级行累加代替总计。

        按①模块接口盘点、②接口分析、③场景自动化、④接口覆盖顺序报告；ApiInfo绑定另列，不合成未经定义的总完成率。
        排除接口及其场景不参与覆盖统计；暂不处理单独列示。执行通过率不等于覆盖完成率，
        执行失败不直接代表覆盖未完成。百分比为0–100，零分母返回null，不能视为100%完成。
        汇总不受明细分页影响；definitions 提供口径，scope 标明范围，仅反映账号可见数据。
        """
        result = ModuleCoverageService.analysis_metrics(
            user=current_user(), project_product_id=project_product_id, project_id=project_id,
            module_id=module_id, repository_key=repository_key, branch=branch,
        )
        rows, count, page, page_size = paginate_list(result["overview"]["modules"], page, page_size)
        result["overview"]["modules"] = {"items": rows, "count": count, "page": page, "page_size": page_size}
        return ok(result)
