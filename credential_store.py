"""Store API credentials in the operating system's secure credential service."""

import sys

from windows_credentials import (
    CredentialStoreError,
    delete_secret as _delete_windows_secret,
    read_secret as _read_windows_secret,
    write_secret as _write_windows_secret,
)


_LINUX_SERVICE = "TranslatorAI API Pool"
_MAX_SECRET_BYTES = 2560


def _linux_secret_service_backend():
    try:
        from keyring.backends.SecretService import Keyring

        backend = Keyring()
        if backend.priority <= 0:
            raise RuntimeError("Secret Service backend is unavailable")
        return backend
    except Exception as exc:
        raise CredentialStoreError(
            "Linux API Key 持久化需要当前用户会话中可用且已解锁的 Freedesktop Secret Service。"
        ) from exc


def _validate_secret(secret):
    if not isinstance(secret, str):
        raise CredentialStoreError("Key 格式无效。")
    try:
        encoded = secret.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise CredentialStoreError("Key 格式无效。") from exc
    if not encoded or len(encoded) > _MAX_SECRET_BYTES:
        raise CredentialStoreError("Key 为空或超过凭据存储支持的长度。")


def write_secret(target, secret):
    _validate_secret(secret)
    if sys.platform == "win32":
        return _write_windows_secret(target, secret)
    if sys.platform.startswith("linux"):
        try:
            _linux_secret_service_backend().set_password(
                _LINUX_SERVICE, target, secret
            )
            return
        except CredentialStoreError:
            raise
        except Exception as exc:
            raise CredentialStoreError(
                "无法写入 Linux Secret Service 系统密钥库。"
            ) from exc
    raise CredentialStoreError(
        "API Key 持久化仅支持 Windows Credential Manager 和 Linux Secret Service。"
    )


def read_secret(target):
    if sys.platform == "win32":
        return _read_windows_secret(target)
    if sys.platform.startswith("linux"):
        try:
            secret = _linux_secret_service_backend().get_password(
                _LINUX_SERVICE, target
            )
        except CredentialStoreError:
            raise
        except Exception as exc:
            raise CredentialStoreError(
                "无法读取 Linux Secret Service 系统密钥库。"
            ) from exc
        if secret is None:
            raise CredentialStoreError("系统密钥库中找不到该 API 凭据。")
        return secret
    raise CredentialStoreError(
        "API Key 持久化仅支持 Windows Credential Manager 和 Linux Secret Service。"
    )


def delete_secret(target):
    if sys.platform == "win32":
        return _delete_windows_secret(target)
    if sys.platform.startswith("linux"):
        try:
            backend = _linux_secret_service_backend()
            if backend.get_password(_LINUX_SERVICE, target) is None:
                return
            backend.delete_password(_LINUX_SERVICE, target)
            return
        except CredentialStoreError:
            raise
        except Exception as exc:
            raise CredentialStoreError(
                "无法从 Linux Secret Service 系统密钥库删除凭据。"
            ) from exc
    raise CredentialStoreError(
        "API Key 持久化仅支持 Windows Credential Manager 和 Linux Secret Service。"
    )
