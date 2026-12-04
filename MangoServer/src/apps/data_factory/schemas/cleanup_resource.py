import re
from typing import Literal

from pydantic import Field, field_validator

from src.apps.data_factory.enums.cleanup_resource import EsCleanupModeEnum
from src.apps.data_factory.enums.cleanup import DataFactoryCleanupModeEnum
from src.apps.data_factory.schemas.performance import DatasourceInfrastructureIssue
from src.common.schemas import StrictSchema
from src.apps.data_factory.schemas.elasticsearch import EsIndexTemplate
from src.apps.data_factory.schemas.cleanup_history import CleanupHistoryEntry


class EsCleanupLineageRule(StrictSchema):
    entity_id: int = Field(gt=0)
    parent_field: str = Field(max_length=128, pattern=r'^[A-Za-z_][A-Za-z0-9_]*$',
        description='子记录中的父引用字段，其值必须等于本次根记录已冻结的ES文档ID；不推测SQL主键/业务ID映射。')
    tenant_field: str = Field(max_length=128, pattern=r'^[A-Za-z_][A-Za-z0-9_]*$')
    id_field: str = Field(default='id', max_length=128, pattern=r'^[A-Za-z_][A-Za-z0-9_]*$')
    collection_path: str = Field(max_length=256, pattern=r'^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$')
    document_id_path: str = Field(max_length=256, pattern=r'^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$')

    @field_validator('parent_field', 'tenant_field', 'id_field', 'collection_path', 'document_id_path')
    @classmethod
    def reject_credentials(cls, value):
        if re.search(r'password|passwd|pwd|token|secret|cookie|authorization|credential', value, re.IGNORECASE):
            raise ValueError('资源定位字段不能是凭据字段')
        return value


class EsCleanupLineageRow(StrictSchema):
    item_id: int = Field(gt=0)
    primary_value: str = Field(min_length=1, max_length=256)
    document_id: str = Field(min_length=1, max_length=256, pattern=r'^[A-Za-z0-9_-]+$')


class EsCleanupMemberRule(StrictSchema):
    """整组删除所需的成员映射；所有实体必须属于根记录的SQL绑定。"""
    entity_ids: list[int] = Field(min_length=1, max_length=10)
    id_field: str = Field(default='id', pattern=r'^[A-Za-z_][A-Za-z0-9_]*$', max_length=128)
    group_field: str = Field(default='group_id', pattern=r'^[A-Za-z_][A-Za-z0-9_]*$', max_length=128)
    tenant_field: str = Field(default='tenant_id', pattern=r'^[A-Za-z_][A-Za-z0-9_]*$', max_length=128)
    collection_path: str = Field(pattern=r'^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$', max_length=256)
    document_id_path: str = Field(pattern=r'^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$', max_length=256)
    document_group_path: str = Field(pattern=r'^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$', max_length=256)
    document_tenant_path: str = Field(pattern=r'^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$', max_length=256)

    @field_validator('entity_ids', mode='before')
    @classmethod
    def unique_entities(cls, value):
        if (not isinstance(value, list) or any(type(item) is not int or item <= 0 for item in value)
                or len(set(value)) != len(value)):
            raise ValueError('成员实体必须是非重复的正整数')
        return value

    @field_validator('id_field', 'group_field', 'tenant_field', 'collection_path',
                     'document_id_path', 'document_group_path', 'document_tenant_path')
    @classmethod
    def reject_credentials(cls, value):
        if re.search(r'password|passwd|pwd|token|secret|cookie|authorization|credential', value, re.IGNORECASE):
            raise ValueError('成员归属路径不能包含凭据字段')
        return value


class EsCleanupMemberSource(StrictSchema):
    entity_id: int = Field(gt=0)
    table_name: str = Field(pattern=r'^[A-Za-z_][A-Za-z0-9_]*$', max_length=128)
    primary_key: str = Field(pattern=r'^[A-Za-z_][A-Za-z0-9_]*$', max_length=128)
    schema_name: str = Field(default='', pattern=r'^(?:[A-Za-z_][A-Za-z0-9_]*)?$', max_length=128)


class EsCleanupRule(StrictSchema):
    datasource_alias_id: int = Field(gt=0)
    document_id_field: str | None = Field(
        default=None, max_length=128, pattern=r'^[A-Za-z_][A-Za-z0-9_]*$',
        description='ES文档ID取自本次落库记录的哪个字段；不传/null使用数据库主键。显式指定后缺值必须失败，不回退主键。',
    )
    index_template: EsIndexTemplate = Field(
        description='精确索引名称，支持固定名称、example_{tenant}或单独{tenant}；最多一个末尾租户占位符，禁止通配符、多索引及路径。渲染后仍校验实际索引和资源归属。',
    )
    tenant_field: str = Field(default='tenant_id', max_length=128, pattern=r'^[A-Za-z_][A-Za-z0-9_]*$')
    tenant_path: str = Field(default='tenant_id', max_length=256, pattern=r'^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$')
    mode: EsCleanupModeEnum = EsCleanupModeEnum.VERIFY
    timeout_seconds: int = Field(default=15, ge=2, le=60)
    poll_seconds: int = Field(default=1, ge=1, le=5)
    tenant_lineage: EsCleanupLineageRule | None = Field(default=None,
        description='仅用于根租户字段缺失的局部ES文档：以同执行、同数据库绑定的已创建子记录证明租户和父子归属；必须匹配完整且无重复的子ID集合。不能使用存量行或修改历史冻结规则。')
    member_ownership: EsCleanupMemberRule | None = Field(default=None,
        description='整组文档删除的强制成员核验：同执行SQL身份、组及租户与ES成员逐项核对；删除前按冻结表结构回查整个组SQL为零。')

    @field_validator('tenant_field', 'tenant_path', 'document_id_field')
    @classmethod
    def reject_credential_fields(cls, value):
        if value is not None and re.search(r'password|passwd|pwd|token|secret|cookie|authorization|credential', value, re.IGNORECASE):
            raise ValueError('资源定位字段不能是凭据字段')
        return value


class EsCleanupRules(StrictSchema):
    rules: list[EsCleanupRule] = Field(default_factory=list, max_length=5)


class EsCleanupSnapshot(StrictSchema):
    rule: EsCleanupRule
    binding_id: int = Field(gt=0)
    connection_id: int = Field(gt=0)
    connection_version: str
    environment: int = Field(ge=0)
    index: str = Field(min_length=1, max_length=255, pattern=r'^[a-z0-9][a-z0-9_-]*$')
    document_id: str = Field(min_length=1, max_length=256, pattern=r'^[A-Za-z0-9_-]+$')
    document_id_field: str | None = Field(default=None, max_length=128, pattern=r'^[A-Za-z_][A-Za-z0-9_]*$')
    row_primary_value: str | None = Field(default=None, min_length=1, max_length=256)
    tenant: str = Field(min_length=1, max_length=128)
    baseline_absent: bool
    requested_index: str | None = Field(default=None, max_length=255, pattern=r'^[a-z0-9][a-z0-9_-]*$')
    index_uuid: str | None = Field(default=None, min_length=1, max_length=128)
    lineage_rows: list[EsCleanupLineageRow] = Field(default_factory=list, max_length=100)
    member_sources: list[EsCleanupMemberSource] = Field(default_factory=list, max_length=10)
    member_rows: list[EsCleanupLineageRow] = Field(default_factory=list, max_length=1000)


class EsCleanupCheckResult(StrictSchema):
    snapshot_index: int | None = Field(default=None, ge=0, le=4)
    index: str
    document_id: str
    success: bool
    checked_at: str
    attempts: int = Field(ge=0)
    error: str = ''
    compensation_digest: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')


class EsCleanupCheckpoint(StrictSchema):
    task_id: int | None = Field(default=None, ge=1)
    snapshot_index: int = Field(ge=0, le=4)
    generation: int = Field(ge=0)
    started_at: float
    deadline: float
    next_check_at: float
    last_checked_at: float | None = None
    absent_count: int = Field(default=0, ge=0)
    final_count: int = Field(default=0, ge=0)
    attempts: int = Field(default=0, ge=0)
    interval: float = Field(default=1, ge=1, le=5)
    last_probe_seconds: float = Field(default=0, ge=0)
    processing_seconds: float = Field(default=0, ge=0)
    restart_count: int = Field(default=0, ge=0)
    version_conflicts: int = Field(default=0, ge=0)
    late_recoveries: int = Field(default=0, ge=0, le=2)
    late_recovery_pending: bool = False
    compensation_digest: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')


class EsUnknownPermit(StrictSchema):
    group: str = Field(pattern=r'^[a-f0-9]{32}$')
    owner: str = Field(pattern=r'^[a-f0-9]{32}$')
    index: str
    document_id: str


class EsUncertainRequest(StrictSchema):
    request_id: str = Field(min_length=1, max_length=128)
    index: str
    document_id: str


class EsCleanupCompensation(StrictSchema):
    snapshot_index: int = Field(ge=0, le=4)
    snapshot_digest: str = Field(pattern=r'^[a-f0-9]{64}$')
    operator_id: int = Field(gt=0)
    authorized_at: str
    reason: str = Field(min_length=1, max_length=500)
    tenant_lineage: EsCleanupLineageRule | None = None
    lineage_rows: list[EsCleanupLineageRow] = Field(default_factory=list, max_length=100)
    seq_no: int = Field(ge=0)
    primary_term: int = Field(ge=1)

    @field_validator('reason')
    @classmethod
    def meaningful_reason(cls, value):
        if not value.strip():
            raise ValueError('补偿原因不能为空')
        return value.strip()


class CleanupResourceState(StrictSchema):
    cleanup_history: list['CleanupHistoryEntry'] = Field(default_factory=list)
    version: int = Field(default=1, ge=1, le=1)
    snapshots: list[EsCleanupSnapshot] = Field(default_factory=list, max_length=5)
    sql_cleaned: bool = False
    results: list[EsCleanupCheckResult] = Field(default_factory=list, max_length=5)
    checkpoints: list[EsCleanupCheckpoint] = Field(default_factory=list, max_length=5)
    unknown_permits: list[EsUnknownPermit] = Field(default_factory=list, max_length=64)
    uncertain_requests: list[EsUncertainRequest] = Field(default_factory=list, max_length=64)
    compensations: list[EsCleanupCompensation] = Field(default_factory=list, max_length=5)


class FactoryExecutionOwner(StrictSchema):
    process_token: str = Field(min_length=1, max_length=64)
    process_started_at: str = Field(min_length=1, max_length=64)
    worker_name: str = Field(min_length=1, max_length=128)
    trace_id: int | None = Field(default=None, ge=1)
    trace_key: str | None = Field(default=None, max_length=64)


class CleanupTaskPayload(StrictSchema):
    execution_id: int = Field(ge=1)
    mode: DataFactoryCleanupModeEnum = DataFactoryCleanupModeEnum.SCHEDULED
    force_cleanup: bool = True
    allow_missing: bool = True
    parent_case_detail_id: int | None = Field(default=None, ge=1)
    parent_attempt: int | None = Field(default=None, ge=1)
    recovery_owner: FactoryExecutionOwner | None = None

    @field_validator('mode', mode='before')
    @classmethod
    def parse_mode(cls, value):
        return DataFactoryCleanupModeEnum(value)


class CleanupReportOwner(StrictSchema):
    parent_case_detail_id: int = Field(ge=1)
    parent_attempt: int = Field(ge=1)


class FactoryProcessTerminationEvidence(StrictSchema):
    """运维独立核实的容器终止证据；不代表业务请求成功或资源无残留。"""
    owner: FactoryExecutionOwner
    source: Literal['kubelet_container_terminated']
    namespace: str = Field(min_length=1, max_length=128)
    pod_name: str = Field(min_length=1, max_length=128)
    pod_uid: str = Field(pattern=r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$')
    container_id: str = Field(pattern=r'^[a-z0-9]+://[a-f0-9]{64}$')
    container_started_at: float = Field(ge=0)
    terminated_at: float = Field(ge=0)
    source_event_ref: str = Field(min_length=1, max_length=128)
    evidence_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    reviewed_by: str = Field(min_length=1, max_length=64)


class FactoryExecutionReconciliation(StrictSchema):
    checked_at: str
    reason: str
    previous_error: str | None = Field(default=None, max_length=1000)
    process_termination: FactoryProcessTerminationEvidence | None = None


class CleanupTaskProgress(StrictSchema):
    started_at: float | None = None
    sql_done: bool = False
    active_seconds: float = Field(default=0, ge=0)
    resource_wait_seconds: float = Field(default=0, ge=0)
    sql_seconds: float = Field(default=0, ge=0)
    es_seconds: float = Field(default=0, ge=0)
    verification_failed: bool = False
    generation: int = Field(default=0, ge=0)
    claim_token: str | None = Field(default=None, max_length=32)
    infrastructure_issues: list[DatasourceInfrastructureIssue] = Field(default_factory=list)
    reconciliation: FactoryExecutionReconciliation | None = None
