import hashlib
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from src.apps.auto_api.exceptions import AutoApiError
from src.apps.auto_api.models import ApiCase, ApiCaseRelease, ModuleCoverageModuleInterface
from src.apps.auto_api.services.coverage.module_coverage import ModuleCoverageService as Service
from src.apps.auto_api.services.coverage.parts.binding import ModuleCoverageCaseBindingService as Binding
from src.apps.auto_api.tests.test_module_coverage import valid_payload


class ModuleCoverageBindingTests(SimpleTestCase):
    def setUp(self):
        self.case = SimpleNamespace(id=4055, project_product_id=3, module_id=1098)
        self.targets = [SimpleNamespace(api_info_id=1166, api_info_release=SimpleNamespace(id=71, api_info_id=1166))]
        self.revision = SimpleNamespace(id=7937, api_case_id=4055, steps=Mock())
        self.evidence = valid_payload()
        source_hash = hashlib.sha256(self.evidence['interface_source_key'].encode()).hexdigest()
        self.previous = SimpleNamespace(id=1556, project_product_id=3, module_id=1089,
            api_case_id=4055, api_case_release_id=7937, removed_at=None,
            repository_key='backend', branch='test', interface_source_key_hash=source_hash)
        self.interface = SimpleNamespace(project_product_id=3, module_id=1089,
            api_info_id=1166, api_info_binding_status='bound', source_key_hash=source_hash,
            lifecycle_status='active', removed_at=None,
            method='POST', url='/api/orders/search',
            node_ids=self.evidence['covered_node_ids'], branch_ids=self.evidence['covered_branch_ids'],
            repository_key='backend', branch='test',
            api_info=SimpleNamespace(id=1166, project_product_id=3, module_id=1089, protocol_type='http'))

    def validate(self, *, previous=True, consumer=True, case_id=4055, revision_id=7937, evidence=None):
        targets = Mock()
        targets.select_related.return_value = [step for step in self.targets if step.api_info_id == 1166]
        targets.exists.return_value = bool(targets.select_related.return_value)
        self.revision.steps.filter.return_value = targets
        with patch.object(ApiCase.objects, 'filter') as cases, \
                patch.object(ApiCaseRelease.objects, 'filter') as revisions, \
                patch.object(ModuleCoverageModuleInterface.objects, 'filter') as consumers:
            cases.return_value.first.return_value = self.case
            revisions.return_value.first.return_value = self.revision
            consumers.return_value.exists.return_value = consumer
            return Binding.validate(3, 1089, case_id, revision_id, interface=self.interface,
                                    previous=self.previous if previous else None,
                                    coverage_payload=evidence)


    def test_cross_module_consumer_uses_exact_relational_version(self):
        self.assertEqual(self.validate(previous=False, evidence=self.evidence), (self.case, self.revision))
        self.revision.steps.filter.assert_called_once_with(api_info_id=1166)

    def test_current_interface_definition_does_not_override_pinned_revision(self):
        self.interface.method = 'GET'
        self.interface.url = '/changed'
        self.assertEqual(self.validate(previous=True), (self.case, self.revision))
        self.assertEqual(self.targets[0].api_info_release.id, 71)

    def test_every_target_call_must_have_matching_interface_revision(self):
        for revision in (None, SimpleNamespace(id=99, api_info_id=99)):
            with self.subTest(revision=revision):
                self.targets.append(SimpleNamespace(api_info_id=1166, api_info_release=revision))
                with self.assertRaises(AutoApiError):
                    self.validate(previous=False, evidence=self.evidence)
                self.targets.pop()

    def test_other_interface_steps_do_not_satisfy_coverage(self):
        self.targets[0].api_info_id = 999
        with self.assertRaises(AutoApiError):
            self.validate(previous=False, evidence=self.evidence)

    def test_consumer_requires_real_evidence_and_owner_or_consumer_relation(self):
        with self.assertRaises(AutoApiError):
            self.validate(previous=False, evidence=None)
        with self.assertRaises(AutoApiError):
            self.validate(previous=False, consumer=False, evidence=self.evidence)

    def test_owner_case_does_not_need_an_extra_consumer_relation(self):
        self.interface.api_info.module_id = self.case.module_id
        self.assertEqual(self.validate(previous=False, consumer=False, evidence=self.evidence),
                         (self.case, self.revision))

    def test_cross_product_case_is_rejected(self):
        self.case.project_product_id = 99
        with self.assertRaises(AutoApiError):
            self.validate()

    def test_history_does_not_guess_a_missing_version(self):
        self.previous.api_case_release_id = None
        with self.assertRaises(AutoApiError):
            self.validate(revision_id=None)

    def test_same_module_still_requires_target_interface_in_selected_version(self):
        self.case.module_id = 1089
        self.targets = []
        with self.assertRaises(AutoApiError):
            self.validate()

    def test_upload_entry_delegates_to_shared_binding_validation(self):
        with patch.object(Binding, 'validate', return_value=(self.case, self.revision)) as validate:
            Service.validate_api_case(SimpleNamespace(project_product_id=3), 1089, 4055, 7937,
                                      interface_snapshot=self.interface, coverage_case=self.previous)
        validate.assert_called_once_with(3, 1089, 4055, 7937,
            interface=self.interface, previous=self.previous, coverage_payload=None)
