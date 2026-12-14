from django.contrib.auth.hashers import identify_hasher
from django.test import SimpleTestCase
from mangotools.data_processor import EncryptionTool

from src.apps.user.services.authentication.password import double_md5, encode_plain_password, verify_password_digest


class PasswordVerificationTests(SimpleTestCase):
    def test_valid_digest_cannot_authenticate_against_legacy_md5_storage(self):
        password = 'LegacyPasswordForTest1!'
        digest = double_md5(password)
        for stored in (EncryptionTool.md5_32_small(password), digest):
            with self.subTest(format_length=len(stored)):
                self.assertFalse(verify_password_digest(digest, stored))

    def test_current_hash_is_unchanged_and_cannot_be_replayed(self):
        stored = encode_plain_password('CurrentPasswordForTest1!')
        self.assertEqual(identify_hasher(stored).algorithm, 'pbkdf2_sha256')
        self.assertTrue(verify_password_digest(double_md5('CurrentPasswordForTest1!'), stored))
        self.assertFalse(verify_password_digest(double_md5('WrongPasswordForTest!'), stored))
        self.assertFalse(verify_password_digest(stored, stored))

    def test_missing_credentials_are_rejected(self):
        for supplied, stored in ((None, 'value'), ('value', None), ('', ''), (123, 'value')):
            self.assertFalse(verify_password_digest(supplied, stored))

    def test_unrecognized_stored_value_is_rejected(self):
        stored = 'not-a-legacy-digest'
        self.assertFalse(verify_password_digest(EncryptionTool.md5_32_small(stored), stored))
