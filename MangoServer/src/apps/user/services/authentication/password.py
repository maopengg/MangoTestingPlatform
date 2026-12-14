import re
from functools import cache

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import CommonPasswordValidator
from django.core.exceptions import ValidationError
from mangotools.data_processor import EncryptionTool

from src.apps.user.exceptions import (
    USER_PASSWORD_PLAINTEXT_REQUIRED,
    USER_PASSWORD_TOO_EASY_TO_GUESS,
    USER_PASSWORD_TOO_SHORT,
    UserError,
)

MIN_USER_PASSWORD_LENGTH = 8


@cache
def _common_password_validator() -> CommonPasswordValidator:
    return CommonPasswordValidator()


def validate_new_password(password: str, *, username: str, name: str) -> None:
    """Validate user-chosen passwords without requiring character classes."""
    if not isinstance(password, str) or len(password) < MIN_USER_PASSWORD_LENGTH:
        raise UserError(USER_PASSWORD_TOO_SHORT, value=(MIN_USER_PASSWORD_LENGTH,))
    if re.fullmatch(r'[a-fA-F0-9]{32}', password):
        raise UserError(USER_PASSWORD_PLAINTEXT_REQUIRED)
    normalized = password.strip().casefold()
    account = username.strip().casefold()
    if not normalized or normalized in (account, account.partition('@')[0], name.strip().casefold()):
        raise UserError(USER_PASSWORD_TOO_EASY_TO_GUESS)
    try:
        _common_password_validator().validate(password)
    except ValidationError:
        raise UserError(USER_PASSWORD_TOO_EASY_TO_GUESS) from None


def double_md5(value: str) -> str:
    first = EncryptionTool.md5_32_small(value)
    return EncryptionTool.md5_32_small(first)


def encode_plain_password(password: str) -> str:
    """Hash the credential digest expected by existing web and actuator clients."""
    return make_password(double_md5(password))


def verify_password_digest(password_digest: str | None, stored_password: str | None) -> bool:
    """Verify the client digest against the stored Django password hash."""
    if not isinstance(password_digest, str) or not password_digest:
        return False
    if not isinstance(stored_password, str) or not stored_password:
        return False
    return check_password(password_digest, stored_password)
