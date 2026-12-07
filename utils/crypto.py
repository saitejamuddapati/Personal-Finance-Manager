"""
AI Personal Finance Manager - Field-Level Encryption & Secret Key Utilities

Uses Fernet (AES-128-CBC + HMAC-SHA256) with a key derived via HKDF-SHA256
from ENCRYPTION_KEY (or a persistent machine-local secret file in data/.secrets).
"""

import base64
import hashlib
import hmac
import os
import secrets
import tempfile
from pathlib import Path
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _get_or_create_secret(env_name: str, filename: str, default_dir: Optional[Path] = None) -> str:
    """
    Resolve a cryptographic secret from environment or a persistent local secret file
    with restricted permissions. Avoids insecure hardcoded secrets in source code.
    """
    env_val = os.environ.get(env_name)
    if env_val and len(env_val.strip()) >= 32:
        return env_val.strip()

    if default_dir is not None:
        secret_dir = default_dir
    elif os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
        secret_dir = Path(tempfile.gettempdir()) / "aurelia_secrets"
    else:
        secret_dir = Path(__file__).resolve().parent.parent / "data" / ".secrets"
    secret_dir.mkdir(parents=True, exist_ok=True)
    secret_file = secret_dir / filename

    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored

    generated = secrets.token_urlsafe(48)
    secret_file.write_text(generated, encoding="utf-8")
    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return generated


def get_jwt_secret() -> str:
    return _get_or_create_secret("JWT_SECRET_KEY", "jwt_secret.key")


def get_encryption_master_key() -> str:
    return _get_or_create_secret("ENCRYPTION_KEY", "master_encryption.key")


class FieldEncryptor:
    """Encrypts and decrypts sensitive PII/financial tokens (UPI VPAs, webhook secrets)."""

    def __init__(self, master_secret: Optional[str] = None):
        secret = (master_secret or get_encryption_master_key()).encode("utf-8")
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"ai-finance-manager-field-enc-v1",
            info=b"fernet-key",
        )
        derived_key = base64.urlsafe_b64encode(hkdf.derive(secret))
        self._fernet = Fernet(derived_key)

    def encrypt(self, plaintext: Optional[str]) -> Optional[str]:
        if plaintext is None or plaintext == "":
            return None
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: Optional[str]) -> Optional[str]:
        if not ciphertext:
            return None
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except InvalidToken:
            return None


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def verify_hmac_sha256(secret: str, raw_body: bytes, provided_signature: str) -> bool:
    """Constant-time HMAC-SHA256 verification for bank/UPI webhooks."""
    if not secret or not provided_signature:
        return False
    sig = provided_signature.strip()
    if sig.startswith("sha256="):
        sig = sig[7:]
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig.lower())


_encryptor: Optional[FieldEncryptor] = None


def get_encryptor() -> FieldEncryptor:
    global _encryptor
    if _encryptor is None:
        _encryptor = FieldEncryptor()
    return _encryptor
