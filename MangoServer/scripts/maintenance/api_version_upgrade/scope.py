"""Selection policy for the three current configuration states, not historical versions."""
from django.db.models import Q

CURRENT_SCOPE = 'current-and-required-dependencies-v2'


def verify_checkpoint(marker, backup):
    if marker and (marker.get('backup') != backup or marker.get('scope') != CURRENT_SCOPE):
        raise RuntimeError('迁移检查点的备份或范围不一致，请先从原备份恢复；不能混用不同依赖保留策略')


def retained_versions(rows):
    return rows.filter(Q(status='prepublished') | Q(status='published', is_current=True))


def selected_revisions(revisions, versions):
    # 历史模型默认按修订号排序；大 JSON 行参与 filesort 会耗尽 MySQL sort_buffer。
    return revisions.filter(pk__in=retained_versions(versions).values('revision_id')).order_by('pk')


def verify_unique_states(versions, owner_field):
    seen = set()
    for owner, status in retained_versions(versions).values_list(owner_field, 'status'):
        key = (owner, status)
        if key in seen:
            raise RuntimeError(f'当前版本状态不唯一：{owner_field}={owner}, status={status}')
        seen.add(key)


def legacy_reference(revision_id, release_id):
    return {'revision_id': revision_id, 'release_id': release_id, 'configuration_migrated': False}
