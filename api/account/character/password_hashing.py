"""api/account/character/password_hashing.py — password hashing for login auth.

Scaled-down analogue of rsmod's api/pw-hash (Argon2PasswordHashing /
PasswordHashing): same hash()/verify() shape, but stdlib-only
(PBKDF2-HMAC-SHA256) so there is no new dependency for a small private
server. rsmod uses memory-hard Argon2; PBKDF2 is not memory-hard but is
universally available and more than adequate for a handful of trusted
accounts. To match rsmod exactly later, swap the two function bodies for
argon2-cffi — the stored string is self-describing (algorithm + iteration
count are encoded in it), so hashes written now keep verifying across an
upgrade.

Stored format (one string, persisted as the save-dict "password_hash"):
    pbkdf2_sha256$<iterations>$<salt_b64>$<hash_b64>
"""

import base64
import hashlib
import hmac
import secrets

_ALGO = "pbkdf2_sha256"
# OWASP 2023 baseline for PBKDF2-HMAC-SHA256. Tunable: raising this only
# affects newly created hashes; existing ones carry their own iteration
# count in the stored string and keep verifying.
_ITERATIONS = 600_000
_SALT_BYTES = 16
_DKLEN = 32


def _derive(password, salt, iterations):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations, dklen=_DKLEN
    )


def hash_password(password):
    """Hash a plaintext password into a self-describing storable string."""
    salt = secrets.token_bytes(_SALT_BYTES)
    dk = _derive(password, salt, _ITERATIONS)
    return "{}${}${}${}".format(
        _ALGO,
        _ITERATIONS,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(dk).decode("ascii"),
    )


def verify_password(stored, password):
    """True iff password matches the stored hash. Never raises: any
    malformed or unknown stored value returns False."""
    try:
        algo, iters_s, salt_b64, hash_b64 = stored.split("$")
        if algo != _ALGO:
            return False
        iterations = int(iters_s)
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
    except (ValueError, AttributeError, TypeError):
        return False
    dk = _derive(password, salt, iterations)
    return hmac.compare_digest(dk, expected)
