"""Compute the minimal immutable configuration closure of current executable assets."""
from django.db.models import Q


class DependencyScope:
    def __init__(self, apps, alias):
        self.apps, self.alias = apps, alias
        self.case_release_ids, self.case_revision_ids = set(), set()
        self.info_release_ids, self.info_revision_ids, self.editing_info_ids = set(), set(), set()
        case_versions = list(self.rows('ApiCaseRelease').values('id', 'api_case_id', 'revision_id', 'status', 'is_current'))
        info_versions = list(self.rows('ApiInfoRelease').values('id', 'api_info_id', 'revision_id', 'status', 'is_current'))
        self.current_case_ids = {row['id'] for row in case_versions if self.current(row)}
        self.current_info_ids = {row['id'] for row in info_versions if self.current(row)}
        self.case_release_ids.update(self.current_case_ids)
        self.info_release_ids.update(self.current_info_ids)
        for app, name, revision, release in (
                ('task_center', 'TasksDetails', 'api_case_revision_id', 'api_case_release_id'),
                ('auto_perf', 'PerfScenario', 'source_case_revision_id', 'source_case_release_id'),
                ('auto_api', 'ModuleCoverageCase', 'api_case_revision_id', 'api_case_release_id')):
            rows = self.rows(name, app)
            fields = {field.attname for field in rows.model._meta.fields}
            references = rows.values_list(revision, release) if release in fields else (
                (value,None) for value in rows.values_list(revision,flat=True))
            for revision_id, release_id in references:
                if revision_id:
                    self.case_revision_ids.add(revision_id)
                if release_id:
                    self.case_release_ids.add(release_id)
        self.complete(case_versions, self.case_release_ids, self.case_revision_ids)
        steps = self.rows('ApiCaseDetailed')
        if 'release' in {field.name for field in steps.model._meta.fields}:
            steps = steps.filter(Q(release__isnull=True) | Q(release__status='draft'))
        for info_id, revision_id in steps.values_list('api_info_id', 'pinned_api_info_revision_id'):
            if revision_id:
                self.info_revision_ids.add(revision_id)
            else:
                self.editing_info_ids.add(info_id)
        for payload in self.rows('ApiCaseRevision').filter(pk__in=self.case_revision_ids).order_by('pk').values_list('payload', flat=True).iterator(chunk_size=50):
            for step in payload.get('api_case_detailed', []):
                if step.get('api_info_revision_id'):
                    self.info_revision_ids.add(step['api_info_revision_id'])
        for name, field in [('EvaluationCase', 'config'), ('EvaluationDatasetItem', 'data_source'),
                            ('EvaluationDatasetVersion', 'schema_snapshot')]:
            for config in self.rows(name, 'evaluation').values_list(field, flat=True).iterator(chunk_size=100):
                config = config or {}
                binding = config.get('target', config).get('binding')
                bindings = ([binding] if isinstance(binding, dict) else []) + (config.get('workflow') or {}).get('bindings', [])
                for binding in bindings:
                    ref = binding.get('version_ref') or {}
                    if ref.get('kind') == 'api_info_revision':
                        self.info_revision_ids.add(ref['id'])
                    elif ref.get('kind') == 'api_info_release':
                        self.info_release_ids.add(ref['id'])
                    if binding.get('revision_id'):
                        self.info_revision_ids.add(binding['revision_id'])
                    if binding.get('release_id'):
                        self.info_release_ids.add(binding['release_id'])
        self.complete(info_versions, self.info_release_ids, self.info_revision_ids)
        infos = self.rows('ApiInfo')
        if 'migration_frozen' in {field.name for field in infos.model._meta.fields}:
            self.info_release_ids.update(infos.filter(pk__in=self.editing_info_ids,
                migration_frozen__isnull=False).values_list('migration_frozen_id', flat=True))

    @staticmethod
    def current(row):
        return row['status'] == 'prepublished' or (row['status'] == 'published' and row['is_current'])

    @staticmethod
    def complete(versions, release_ids, revision_ids):
        revision_ids.update(row['revision_id'] for row in versions if row['id'] in release_ids and row['revision_id'])
        represented = {row['revision_id'] for row in versions if row['id'] in release_ids}
        for row in sorted(versions, key=lambda value: value['id']):
            if row['revision_id'] in revision_ids and row['revision_id'] not in represented:
                release_ids.add(row['id'])
                represented.add(row['revision_id'])

    def rows(self, name, app='auto_api'):
        return self.apps.get_model(app, name).objects.using(self.alias)

    def case_versions(self, rows):
        return rows.filter(pk__in=self.case_release_ids).order_by('pk')

    def info_versions(self, rows):
        return rows.filter(pk__in=self.info_release_ids).order_by('pk')
