import unittest
from unittest.mock import patch

from mangoautomation.models import CaseModel
from src.services.ui.test_case import TestCase


class UiCaseEnvironmentScopeTests(unittest.TestCase):

    def test_ui_case_initializes_with_current_execution_contract(self):
        case = CaseModel(
            id=1,
            name='查询记录',
            send_user='tester',
            case_people='tester',
            test_suite_id=None,
            test_suite_details=None,
            project_product=2,
            project_product_name='测试产品',
            module_name='查询模块',
            test_env=1,
            front_custom=[],
            front_sql=[],
            posterior_sql=[],
            parametrize=[],
            steps=[],
            data_factory_execution_ids=[3],
        )
        with patch('src.services.ui.test_case.send_global_msg'):
            runner = TestCase(None, case, None)

        self.assertEqual(runner.case_result.id, case.id)
        self.assertEqual(runner.case_result.test_env, case.test_env)
        self.assertEqual(runner.case_result.data_factory_execution_ids, [3])

    def test_ui_case_environment_scope_defaults_to_common(self):
        matches = TestCase._matches_test_environment

        self.assertTrue(matches({}, 1))
        self.assertTrue(matches({'test_envs': None}, 1))
        self.assertTrue(matches({'test_envs': []}, 1))
        self.assertTrue(matches({'test_envs': [1, 2]}, 1))
        self.assertFalse(matches({'test_envs': [2]}, 1))


if __name__ == '__main__':
    unittest.main()
