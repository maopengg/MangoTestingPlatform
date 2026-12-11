from io import StringIO
from concurrent.futures import ThreadPoolExecutor
from threading import RLock
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from src.apps.user.exceptions import UserError
from src.apps.user.services.preferences.user_config import UserConfigService
from src.apps.user.api.views.user import UserViews


class FirstLoginGuideTests(SimpleTestCase):
    def setUp(self):
        self.current = SimpleNamespace(id=4, config=[], save=MagicMock())
        self.stale = SimpleNamespace(id=4, config=[])
        manager = patch('src.apps.user.services.preferences.user_config.User.objects').start()
        manager.select_for_update.return_value.get.return_value = self.current
        patch('src.apps.user.services.preferences.user_config.transaction.atomic').start()
        self.addCleanup(patch.stopall)

    def update(self, value=True, page='home'):
        claimed = []
        result = UserConfigService.update(self.stale, [{'key': f'first_login_guide_{page}', 'value': value}], claimed_keys=claimed)
        return result, claimed

    def value(self):
        return UserConfigService.value(self.current, 'first_login_guide_home')

    def test_first_claim_and_retries_have_one_winner_without_storing_extra_fields(self):
        result, claimed = self.update()
        self.assertEqual(claimed, ['first_login_guide_home'])
        self.assertIs(result[0]['value'], True)
        self.assertEqual(result[0]['value_type'], 'boolean')
        self.assertEqual(self.update()[1], [])
        self.current.save.assert_called_once()
        self.assertIs(self.current.config[0]['value'], True)

    def test_parallel_claims_are_decided_inside_the_user_row_lock(self):
        lock = RLock()
        with patch('src.apps.user.services.preferences.user_config.transaction.atomic', return_value=lock):
            with ThreadPoolExecutor(max_workers=2) as workers:
                results = list(workers.map(lambda _: self.update(), range(2)))
        self.assertEqual(sum(bool(claimed) for _, claimed in results), 1)
        self.current.save.assert_called_once()

    def test_response_claim_metadata_is_not_persisted_in_user_config(self):
        request = SimpleNamespace(user=SimpleNamespace(user_obj=self.stale),
                                  data=[{'key': 'first_login_guide_home', 'value': True}])
        first = UserViews().update_config(request).data
        second = UserViews().update_config(request).data
        self.assertEqual(first['claimed_keys'], ['first_login_guide_home'])
        self.assertEqual(second['claimed_keys'], [])
        self.assertIs(first['data'][0]['value'], True)
        self.assertNotIn('claimed_keys', self.current.config[0])

    def test_false_can_be_claimed_and_explicit_false_rearms_only_selected_function(self):
        self.update(False)
        self.assertIs(self.value(), False)
        self.assertEqual(self.update()[1], ['first_login_guide_home'])
        self.update(page='api_coverage')
        self.update(False)
        self.assertIs(self.value(), False)
        self.assertIs(UserConfigService.value(self.current, 'first_login_guide_api_coverage'), True)

    def test_clear_rearms_one_page_and_legacy_payload_cannot_claim_it(self):
        self.update()
        UserConfigService.clear(self.current, key='first_login_guide_home')
        with self.assertRaises(UserError):
            self.update({'status': 'completed', 'presentation_id': 'old'})
        self.assertIsNone(UserConfigService.read(self.current, 'first_login_guide_home'))
        self.assertEqual(self.update()[1], ['first_login_guide_home'])

    def test_invalid_values_never_save(self):
        for value in (None, 0, 1, 'true', [], {}, {'status': 'presented'}):
            with self.subTest(value=value), self.assertRaises(UserError):
                self.update(value)
        self.current.save.assert_not_called()

    def test_function_records_and_other_user_config_are_preserved(self):
        self.current.config.append(UserConfigService._entry('interface', {'sideWidth': 220}))
        self.update()
        self.update(page='api_coverage')
        UserConfigService.clear(self.current, key='first_login_guide_api_coverage')
        self.assertIs(self.value(), True)
        self.assertIsNone(UserConfigService.read(self.current, 'first_login_guide_api_coverage'))
        self.assertEqual(UserConfigService.value(self.current, 'interface'), {'sideWidth': 220})
        self.assertEqual(self.update(page='api_coverage')[1], ['first_login_guide_api_coverage'])
        with self.assertRaises(UserError):
            self.update(page='unknown')

    def test_legacy_objects_normalize_without_get_writes_and_explicit_write_persists_booleans(self):
        for old in ({'status': 'presented', 'finished_at': None}, {'status': 'completed'}, {'future': True}, None):
            with self.subTest(old=old):
                self.current.config = [UserConfigService._entry('first_login_guide_home', old)]
                self.current.save.reset_mock()
                self.assertIs(self.value(), True)
                self.current.save.assert_not_called()
                self.assertEqual(self.current.config[0]['value'], old)
                UserConfigService.update(self.stale, [{'key': 'interface', 'value': {'sideWidth': 220}}])
                stored = next(item for item in self.current.config if item['key'] == 'first_login_guide_home')
                self.assertIs(stored['value'], True)
                self.assertEqual(stored['value_type'], 'boolean')

    def test_legacy_global_and_page_records_remain_individually_clearable(self):
        self.current.config = [UserConfigService._entry('first_login_guide', {'status': 'presented'})]
        items = UserConfigService.read(self.current)
        self.assertTrue(all(item['value'] is True for item in items))
        self.assertFalse(any(item['key'] == 'first_login_guide_mcp' for item in items))
        self.assertIsNone(UserConfigService.read(self.current, 'first_login_guide_test_object'))
        UserConfigService.clear(self.current, key='first_login_guide_ui_elements')
        self.assertIs(self.value(), True)
        self.assertIsNone(UserConfigService.read(self.current, 'first_login_guide_ui_elements'))
        self.current.config = [UserConfigService._entry('first_login_guide', {'pages': {'home': {'status': 'completed'}}})]
        self.assertEqual([item['key'] for item in UserConfigService.read(self.current)], ['first_login_guide_home'])

    def test_initialization_seeds_true_and_preserves_existing_configuration(self):
        self.current.config = []
        self.assertTrue(UserConfigService.suppress_first_login_guide(self.current))
        self.assertTrue(all(item['value'] is True for item in self.current.config))
        self.assertFalse(UserConfigService.suppress_first_login_guide(self.current))

    def test_initialization_command_defaults_to_preview(self):
        self.current.config = []
        target = 'src.apps.user.management.commands.initialize_first_login_guide'
        output = StringIO()
        with patch(f'{target}.existing_guide_users', return_value=[self.current]), \
                patch.object(UserConfigService, 'suppress_first_login_guide') as save:
            call_command('initialize_first_login_guide', before='2026-11-27T12:00:00+08:00', stdout=output)
            save.assert_not_called()
            self.assertIn('待处理 1', output.getvalue())

    def test_initialization_command_apply_is_explicit_and_repeatable(self):
        self.current.config = []
        target = 'src.apps.user.management.commands.initialize_first_login_guide'
        with patch(f'{target}.existing_guide_users', return_value=[self.current]):
            for _ in range(2):
                call_command('initialize_first_login_guide', before='2026-11-27T12:00:00+08:00', apply=True, stdout=StringIO())
        self.current.save.assert_called_once()
        self.assertIs(self.value(), True)

    def test_initialization_rejects_invalid_or_timezone_missing_cutoff_before_reading_users(self):
        with patch('src.apps.user.management.commands.initialize_first_login_guide.existing_guide_users') as users:
            for before in ['invalid', '2026-99-27T12:00:00+08:00', '2026-11-27T12:00:00']:
                with self.subTest(before=before), self.assertRaises(CommandError):
                    call_command('initialize_first_login_guide', before=before)
            users.assert_not_called()

    def test_existing_account_claims_missing_test_object_guide_without_reopening_home(self):
        self.current.config = [UserConfigService._entry('first_login_guide_home', True)]
        self.assertEqual(self.update(page='test_object')[1], ['first_login_guide_test_object'])
        self.assertIs(UserConfigService.value(self.current, 'first_login_guide_test_object'), True)
        self.assertEqual(self.update(page='test_object')[1], [])
        self.assertEqual(self.update()[1], [])
        self.current.save.assert_called_once()
