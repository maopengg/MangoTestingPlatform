from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from src.apps.user.api.views.user import LoginViews
from src.apps.user.exceptions import (
    USER_CREDENTIAL_INVALID,
    USER_NON_EMAIL_REGISTRATION_DISABLED,
    USER_PASSWORD_TOO_EASY_TO_GUESS,
    USER_PASSWORD_TOO_SHORT,
    USER_REGISTRATION_ACCOUNT_INVALID,
    USER_REGISTRATION_ACCOUNT_TAKEN,
    USER_REGISTRATION_NAME_TAKEN,
)
from src.apps.user.models import User
from src.apps.user.services.authentication.credential import UserCredentialService
from src.apps.user.services.authentication.password import double_md5, verify_password_digest
from src.apps.user.services.authorization.permission import PermissionMenuService
from src.apps.system.services.configuration.system_config import SystemConfigService


class NonEmailRegistrationTests(SimpleTestCase):
    def setUp(self):
        self.payload = {
            'registration_method': 'account', 'username': '演示账号', 'name': '显示用户名',
            'password': ' 雾林松果远山月光 ', 'confirm_password': ' 雾林松果远山月光 ',
        }

    def register(self, payload=None, *, enabled=True, self_registration=True):
        with patch.object(SystemConfigService, 'get_registration_config', return_value={
            'allow_registration': self_registration, 'allow_non_email_registration': enabled,
            'disabled_message': '自助注册已关闭',
        }):
            return LoginViews().register(SimpleNamespace(data=payload if payload is not None else self.payload))

    def test_both_switches_are_required(self):
        with patch.object(User.objects, 'create') as create:
            self.assertEqual(self.register(enabled=False).data['code'], USER_NON_EMAIL_REGISTRATION_DISABLED.code)
            self.assertEqual(self.register(self_registration=False).data['msg'], '自助注册已关闭')
        create.assert_not_called()

    @patch('src.apps.user.services.account.account_mutation.transaction.atomic', return_value=nullcontext())
    @patch.object(UserCredentialService, 'send_password')
    @patch.object(User, 'unique_api_key', return_value='fixture-key')
    @patch.object(User.objects, 'create')
    @patch.object(User.objects, 'filter')
    @patch.object(PermissionMenuService, 'default_role')
    def test_registration_uses_default_role_stores_hash_and_does_not_send_email(
        self, default_role, query, create, _key, send_password, _atomic,
    ):
        query.return_value.exists.return_value = False
        response = self.register({**self.payload, 'is_super_admin': True, 'role': 99})

        self.assertEqual(response.data['code'], 200)
        self.assertIsNone(response.data['data'])
        stored = create.call_args.kwargs
        self.assertEqual(stored['username'], self.payload['username'])
        self.assertEqual(stored['name'], self.payload['name'])
        self.assertIs(stored['role'], default_role.return_value)
        self.assertFalse(stored['is_super_admin'])
        self.assertEqual(len(stored['config']), 18)
        self.assertTrue(all(item['value'] is False for item in stored['config']))
        self.assertTrue(verify_password_digest(double_md5(self.payload['password']), stored['password'])[0])
        send_password.assert_not_called()

    @patch.object(PermissionMenuService, 'default_role')
    @patch.object(User.objects, 'create')
    def test_shared_password_policy_and_invalid_accounts_prevent_creation(self, create, _role):
        for fields, code in (
            ({'password': 'short', 'confirm_password': 'short'}, USER_PASSWORD_TOO_SHORT.code),
            ({'password': 'password', 'confirm_password': 'password'}, USER_PASSWORD_TOO_EASY_TO_GUESS.code),
            ({'confirm_password': 'different password'}, 300),
            ({'username': 'open'}, USER_REGISTRATION_ACCOUNT_INVALID.code),
            ({'username': 'user@example.com'}, USER_REGISTRATION_ACCOUNT_INVALID.code),
            ({'username': 'a' * 65}, USER_REGISTRATION_ACCOUNT_INVALID.code),
        ):
            with self.subTest(fields=fields):
                self.assertEqual(self.register({**self.payload, **fields}).data['code'], code)
        create.assert_not_called()

    @patch.object(PermissionMenuService, 'default_role')
    @patch.object(User.objects, 'create')
    @patch.object(User.objects, 'filter')
    def test_rejects_duplicate_account_and_display_name(self, query, create, _role):
        for outcomes, code in (
            ([True], USER_REGISTRATION_ACCOUNT_TAKEN.code),
            ([False, True], USER_REGISTRATION_NAME_TAKEN.code),
        ):
            with self.subTest(code=code):
                query.return_value.exists.side_effect = outcomes
                self.assertEqual(self.register().data['code'], code)
        create.assert_not_called()

    def test_reset_endpoint_still_rejects_non_email_account(self):
        response = LoginViews().reset_password_by_email(SimpleNamespace(data={'email': self.payload['username']}))
        self.assertEqual(response.data['code'], USER_CREDENTIAL_INVALID.code)
