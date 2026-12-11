"""Maintainer-only construction of the unified, additive migration bundle.

The resulting migrations are distributed with the release. Operators never run an
autodetector or generate migration files as part of an upgrade.
"""
from copy import deepcopy
from django.db import migrations, models
from django.db.migrations.autodetector import MigrationAutodetector
from django.db.migrations.graph import MigrationGraph
from django.db.migrations.questioner import NonInteractiveMigrationQuestioner
from django.db.migrations.state import ProjectState

SELECTED = {
    'auto_api': ('apicase', 'apicaserelease', 'apicasedetailed', 'apicasedetailedparameter',
        'modulecoveragecase', 'modulecoveragecasesnapshot', 'apiinfo', 'apiinforelease',
        'apiinfohttpconfig', 'apiinfowebsocketconfig', 'apiinfomcpconfig', 'apiinfogrpcconfig'),
    'auto_data_factory': ('datafactorycaseconfig',), 'auto_perf': ('perfscenario',),
    'task_center': ('tasksdetails',), 'test_center': ('testsuitedetails',),
}

def target_state(previous, live):
    state = previous.clone()
    for app, names in SELECTED.items():
        for name in names:
            state.models[app, name] = deepcopy(live.models[app, name])
    for name in ('apicaserevision', 'apiinforevision'):
        state.models.pop(('auto_api', name))
    return state

def expansion_operations(previous, target):
    grouped = {}
    for app, names in SELECTED.items():
        ops = []
        for name in names:
            old, final = previous.models[app, name], target.models[app, name]
            for key, field in final.fields.items():
                if key not in old.fields:
                    value = deepcopy(field)
                    if value.is_relation:
                        value.null = value.blank = True
                    ops.append(migrations.AddField(name, key, value))
            # New frozen rows cannot populate the obsolete owner/revision columns.
            for key in ('revision', 'api_info'):
                if key in old.fields and key not in final.fields:
                    value = deepcopy(old.fields[key])
                    value.null = value.blank = True
                    ops.append(migrations.AlterField(name, key, value))
            if name in ('apicaserelease', 'apiinforelease'):
                for key in ('version_no', 'published_at'):
                    ops.append(migrations.AlterField(name, key, deepcopy(final.fields[key])))
        if ops:
            grouped[app] = ops
    for model, field in (('apicase', 'migration_draft'), ('apiinfo', 'migration_draft'),
                         ('apiinfo', 'migration_frozen'), ('apicaserevision', 'migration_release'),
                         ('apiinforevision', 'migration_release')):
        owner = 'ApiInfoRelease' if model.startswith('apiinfo') else 'ApiCaseRelease'
        grouped['auto_api'].append(migrations.AddField(model, field,
            models.ForeignKey('auto_api.' + owner, null=True, blank=True, related_name='+',
                verbose_name='升级检查点', on_delete=models.SET_NULL)))
    for name in ('apicaserelease', 'apiinforelease'):
        grouped['auto_api'].append(migrations.AddField(name, 'migration_mapping',
            models.JSONField(default=dict, blank=True, verbose_name='升级身份映射')))
    grouped.setdefault('test_center', []).append(migrations.AddField('testsuitedetails', 'migration_backup',
        models.CharField(max_length=64, null=True, blank=True, verbose_name='升级检查点')))
    return grouped

def expanded_state(previous, target):
    state = previous.clone()
    for app, ops in expansion_operations(previous, target).items():
        for operation in ops:
            operation.state_forwards(app, state)
    return state

class VerifiedQuestioner(NonInteractiveMigrationQuestioner):
    def ask_not_null_alteration(self, field_name, model_name):
        return models.NOT_PROVIDED

def build_bundle(loader, live_apps):
    from .convert import convert, verify_before_contract, restore_from_backup_only, preflight_guard
    previous = loader.project_state()
    if ('auto_api', 'apiinforevision') not in previous.models:
        raise RuntimeError('源 migration state 不是受支持的 JSON 版本结构')
    target = target_state(previous, ProjectState.from_apps(live_apps))
    expanded = expanded_state(previous, target)
    graph = MigrationGraph()
    for key, migration in loader.graph.nodes.items():
        graph.add_node(key, migration)
    for key, node in loader.graph.node_map.items():
        for parent in node.parents:
            graph.add_dependency(loader.graph.nodes[key], key, parent.key)
    bundle = []
    def append(app, suffix, ops, dependencies):
        number = max(int(name.split('_')[0]) for label, name in graph.nodes if label == app) + 1
        item = migrations.Migration(f'{number:04d}_api_versions_{suffix}', app)
        item.atomic = False
        item.dependencies = list(dict.fromkeys(dependencies))
        item.operations = ops
        key = (app, item.name)
        graph.add_node(key, item)
        for dep in item.dependencies:
            graph.add_dependency(item, key, dep)
        bundle.append(item)
        return key
    guard = append('auto_api', 'guard', [migrations.RunPython(preflight_guard, restore_from_backup_only)],
                   list(graph.leaf_nodes()))
    expansion = []
    # Keep reviewable App/phase boundaries instead of one migration per field.
    for app, ops in expansion_operations(previous, target).items():
        deps = list(graph.leaf_nodes(app)) + [guard]
        expansion.append(append(app, 'expand', ops, deps))
    deps = list(graph.leaf_nodes())
    data = append('auto_api', 'convert', [migrations.RunPython(convert, restore_from_backup_only, atomic=False)], deps)
    verify = append('auto_api', 'verify', [migrations.RunPython(verify_before_contract, restore_from_backup_only, atomic=False)], [data])
    detector = MigrationAutodetector(expanded, target, VerifiedQuestioner(verbosity=0))
    changes = detector.changes(graph=graph, migration_name='api_versions_contract')
    # Autodetector resolves cross-app constraints. Preserve its topological ordering.
    pending = [(app, item) for app, items in changes.items() for item in items]
    aliases = {}
    while pending:
        ready = [(app, item) for app, item in pending
            if all(dep not in {(a, m.name) for a, m in pending} for dep in item.dependencies)]
        if not ready:
            raise RuntimeError('收口迁移存在循环依赖')
        for app, item in ready:
            deps = [aliases.get(dep, dep) for dep in item.dependencies] + [verify]
            operations = []
            for operation in item.operations:
                if isinstance(operation, migrations.RemoveField) and operation.model_name in (
                        'apiinforevision', 'apicaserevision'):
                    # Dropping an owner column can shrink a UNIQUE(owner, revision_no)
                    # into UNIQUE(revision_no) before DeleteModel on MySQL.
                    operation = migrations.SeparateDatabaseAndState(state_operations=[operation])
                operations.append(operation)
            aliases[app, item.name] = append(app, 'contract', operations, deps)
            pending.remove((app, item))
    return bundle
