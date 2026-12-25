"""dory/core/crypto.py — Fernet encryption for speaker embeddings.

Key is stored in Windows Credential Manager via keyring.
Raw embeddings are never written to disk unencrypted.
"""

from __future__ import annotations

import keyring
import numpy as np
from cryptography.fernet import Fernet, InvalidToken

_SERVICE_NAME = "Dory"
_KEY_NAME = "embedding_key"


def _get_or_create_key() -> bytes:
    """Return the Fernet key from Credential Manager, creating it on first run."""
    stored = keyring.get_password(_SERVICE_NAME, _KEY_NAME)
    if stored:
        return stored.encode()
    key = Fernet.generate_key()
    keyring.set_password(_SERVICE_NAME, _KEY_NAME, key.decode())
    return key


def encrypt_embedding(embedding: np.ndarray) -> bytes:
    """Encrypt a float32 numpy embedding. Returns Fernet ciphertext bytes."""
    raw = embedding.astype(np.float32).tobytes()
    f = Fernet(_get_or_create_key())
    return f.encrypt(raw)


def decrypt_embedding(blob: bytes, *, dim: int) -> np.ndarray:
    """Decrypt a Fernet ciphertext blob back to a float32 numpy array.

    Raises cryptography.fernet.InvalidToken on wrong key or tampered data.
    """
    f = Fernet(_get_or_create_key())
    raw = f.decrypt(blob)  # raises InvalidToken on failure
    return np.frombuffer(raw, dtype=np.float32).reshape(dim)


__all__ = ["encrypt_embedding", "decrypt_embedding", "InvalidToken"]
