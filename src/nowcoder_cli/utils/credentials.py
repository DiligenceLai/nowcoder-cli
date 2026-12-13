"""Credential storage.

Only the minimal ``t`` session cookie is stored, in the OS keyring. Cookie
values are never printed or included in logs.
"""

from __future__ import annotations

from ..config import KEYRING_ACCOUNT, KEYRING_SERVICE, KEYRING_UID_ACCOUNT
from ..errors import AuthMissingError, ConfigError


def _keyring():
    """keyring 导入较重（约 0.3s），仅在真正读写凭证时加载。"""
    import keyring

    return keyring


def _keyring_error():
    from keyring.errors import KeyringError

    return KeyringError


def save_t_cookie(value: str) -> None:
    value = (value or "").strip()
    if not value:
        raise AuthMissingError("Cookie is empty")
    try:
        _keyring().set_password(KEYRING_SERVICE, KEYRING_ACCOUNT, value)
    except _keyring_error() as exc:
        raise ConfigError(
            "Failed to store credential in the OS keyring. "
            f"No plaintext fallback is used. Detail: {exc}"
        ) from exc


def load_t_cookie() -> str | None:
    try:
        value = _keyring().get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
    except _keyring_error() as exc:
        raise ConfigError(f"Failed to access the OS keyring: {exc}") from exc
    return value.strip() if value else None


def require_t_cookie() -> str:
    value = load_t_cookie()
    if not value:
        raise AuthMissingError(
            "No Nowcoder credential found. Run `nowcoder auth login --with-cookie`."
        )
    return value


def save_uid(value: str | None) -> None:
    """Store the public numeric uid (not a secret) alongside the cookie."""
    try:
        if value:
            _keyring().set_password(KEYRING_SERVICE, KEYRING_UID_ACCOUNT, str(value).strip())
        else:
            try:
                _keyring().delete_password(KEYRING_SERVICE, KEYRING_UID_ACCOUNT)
            except _keyring().errors.PasswordDeleteError:
                pass
    except _keyring_error() as exc:
        raise ConfigError(f"Failed to store uid metadata in keyring: {exc}") from exc


def load_uid() -> str | None:
    try:
        value = _keyring().get_password(KEYRING_SERVICE, KEYRING_UID_ACCOUNT)
    except _keyring_error() as exc:
        raise ConfigError(f"Failed to access the OS keyring: {exc}") from exc
    return value.strip() if value else None


def delete_t_cookie() -> bool:
    try:
        _keyring().delete_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
        return True
    except _keyring().errors.PasswordDeleteError:
        return False
    except _keyring_error() as exc:
        raise ConfigError(f"Failed to delete credential from keyring: {exc}") from exc


def delete_uid() -> None:
    try:
        _keyring().delete_password(KEYRING_SERVICE, KEYRING_UID_ACCOUNT)
    except (_keyring_error(), _keyring().errors.PasswordDeleteError):
        pass
