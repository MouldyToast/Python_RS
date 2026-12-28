"""Two-prime RSA for the revision 243 login protocol and unencrypted server keys."""

import base64
import math
import os
import secrets
import sys
import tempfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import repeat
from pathlib import Path

PUBLIC_EXPONENT = 0x10001
CLIENT_KEY_LENGTH = 1024


def _small_factors():
    # One GCD filters candidates before the more expensive primality tests.
    sieve = bytearray(4096)
    for p in range(2, 64):
        if not sieve[p]:
            for multiple in range(p * p, len(sieve), p):
                sieve[multiple] = 1
    return math.prod(i for i in range(3, len(sieve), 2) if not sieve[i])


_SMALL_FACTORS = _small_factors()
# Filter small divisors with a single machine-word product before the large GCD.
_FIRST_FACTORS = math.prod((3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47))


@dataclass(frozen=True, slots=True)
class RSAPublicNumbers:
    e: int
    n: int

    def public_numbers(self):
        return self

    @property
    def key_size(self):
        return self.n.bit_length()


@dataclass(frozen=True, slots=True, repr=False)
class RSAPrivateKey:
    public_numbers: RSAPublicNumbers
    d: int
    p: int
    q: int
    dmp1: int
    dmq1: int
    iqmp: int

    @property
    def key_size(self):
        return self.public_numbers.key_size

    def public_key(self):
        return self.public_numbers

    def private_numbers(self):
        return self


def _rounds(n):
    return 64 if n.bit_length() <= 2048 else 128


def _check_bases(n, count):
    """Strong probable-prime tests with independent, uniformly random bases."""
    if n < 5 or not n & 1:
        return n in (2, 3)
    odd = n - 1
    shifts = (odd & -odd).bit_length() - 1
    odd >>= shifts
    for _ in range(count):
        x = pow(2 + secrets.randbelow(n - 3), odd, n)
        if x in (1, n - 1):
            continue
        for _ in range(shifts - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _workers():
    # Python integer arithmetic only runs in parallel on a free-threaded interpreter.
    if not hasattr(sys, "_is_gil_enabled") or sys._is_gil_enabled():
        return 1
    return min(8, os.process_cpu_count() or 1)


_WORKERS = _workers()
# A single on-demand login helper suffices for the two independent operations.
# Key creation and validation release their larger pools before server startup.
_LOGIN_POOL = ThreadPoolExecutor(1, thread_name_prefix="rsa-login") if _WORKERS > 1 else None


def _validate_factors(p, q):
    if _WORKERS == 1:
        return _check_bases(p, _rounds(p)) and _check_bases(q, _rounds(q))

    # Start with larger batches to limit queue traffic. Leave two single
    # rounds per worker at the end to spread the last checks more evenly.
    pending = deque()
    for n, tail in ((p, 0), (q, 2 * _WORKERS)):
        batches, extra = divmod(_rounds(n) - tail, 4)
        pending.extend(repeat((n, 4), batches))
        pending.extend(repeat((n, 1), tail + extra))

    def check():
        while True:
            try:
                factor, rounds = pending.popleft()
            except IndexError:
                return True
            if not _check_bases(factor, rounds):
                return False

    with ThreadPoolExecutor(_WORKERS - 1) as pool:
        futures = [pool.submit(check) for _ in range(_WORKERS - 1)]
        # No more submissions. Helpers can exit while the caller works.
        # The context manager still joins them before we inspect the results.
        pool.shutdown(wait=False)
        valid = check()
    for future in futures:
        valid = future.result() and valid
    return valid


def _test_factors(pool, p, q, *, checked):
    # Two chunks per worker per factor let idle workers take remaining checks.
    futures = []
    chunks = 2 * _WORKERS
    for n in (p, q):
        count, extra = divmod(_rounds(n) - checked, chunks)
        for i in range(chunks):
            futures.append(pool.submit(_check_bases, n, count + (i < extra)))
    return all(f.result() for f in futures)


def _range_for_bits(bits):
    # Sampling above sqrt(2) * 2**(bits-1) guarantees a full-width product.
    low = (math.isqrt(1 << (2 * bits - 1)) + 1) | 1
    return low, ((1 << bits) - low + 1) // 2


def _candidate(bounds):
    low, count = bounds
    while True:
        n = low + 2 * secrets.randbelow(count)
        if n % PUBLIC_EXPONENT == 1 or math.gcd(n, _FIRST_FACTORS) != 1:
            continue
        if math.gcd(n, _SMALL_FACTORS) == 1:
            return n


def _prime(bounds):
    while True:
        n = _candidate(bounds)
        if _check_bases(n, _rounds(n)):
            return n


def _screen(bounds):
    n = _candidate(bounds)
    return n if _check_bases(n, 1) else None


def _screened(pool, bounds, needed):
    # Consume results in submission order so completion time cannot influence
    # which candidates are selected. Screening alone never authorises a key.
    selected = []
    while len(selected) < needed:
        selected.extend(n for n in pool.map(_screen, repeat(bounds, _WORKERS)) if n is not None)
    return selected[:needed]


def _prime_pair(bits):
    x = _range_for_bits(bits - bits // 2)
    y = _range_for_bits(bits // 2)
    if _WORKERS == 1:
        return _prime(x), _prime(y)
    with ThreadPoolExecutor(_WORKERS) as pool:
        while True:
            if x == y:
                p, q = _screened(pool, x, 2)
            else:
                p, = _screened(pool, x, 1)
                q, = _screened(pool, y, 1)
            if _test_factors(pool, p, q, checked=1):
                return p, q


def generate_rsa_keypair(bits: int = CLIENT_KEY_LENGTH) -> RSAPrivateKey:
    if bits < CLIENT_KEY_LENGTH:
        raise ValueError("RSA keys must be at least 1024 bits")
    e = PUBLIC_EXPONENT
    while True:
        p, q = _prime_pair(bits)
        if p < q:
            p, q = q, p
        if p - q <= 1 << (bits // 2 - 100):
            continue
        d = pow(e, -1, math.lcm(p - 1, q - 1))
        if d > 1 << (bits // 2):
            return RSAPrivateKey(RSAPublicNumbers(e, p * q), d, p, q,
                                 d % (p - 1), d % (q - 1), pow(q, -1, p))


def get_modulus_hex(key: RSAPrivateKey) -> str:
    return format(key.public_key().public_numbers().n, "x")


def rsa_decrypt_raw(ciphertext: bytes, key: RSAPrivateKey) -> bytes:
    """Raw, unsigned RSA with no padding, as required by the native protocol."""
    k = key.private_numbers()
    n, e = k.public_numbers.n, k.public_numbers.e
    c = int.from_bytes(ciphertext, "big") % n
    # Blind each input before the variable-time Python integer operations.
    while True:
        r = 2 + secrets.randbelow(n - 3)
        if math.gcd(r, n) == 1:
            break
    blinded = c * pow(r, e, n) % n
    if _LOGIN_POOL is None:
        a = pow(blinded, k.dmp1, k.p)
        b = pow(blinded, k.dmq1, k.q)
    else:
        # These two operations use the same freshly blinded input and are independent.
        first = _LOGIN_POOL.submit(pow, blinded, k.dmp1, k.p)
        b = pow(blinded, k.dmq1, k.q)
        # A busy worker may not have started yet. Reclaim queued work instead
        # of blocking the login loop. Never duplicate a running operation.
        a = pow(blinded, k.dmp1, k.p) if first.cancel() else first.result()
    m = (b + k.q * ((a - b) * k.iqmp % k.p)) * pow(r, -1, n) % n
    if pow(m, e, n) != c:
        raise ValueError("RSA verification failed")
    return m.to_bytes((m.bit_length() + 7) // 8, "big")


# DER AlgorithmIdentifier for rsaEncryption with NULL parameters (RFC 8017).
_RSA_OID = bytes.fromhex("2a864886f70d010101")
_ALGORITHM = b"\x06\x09" + _RSA_OID + b"\x05\x00"


def _der(tag, data):
    length = len(data)
    size = length.to_bytes((length.bit_length() + 7) // 8, "big")
    prefix = bytes([length]) if length < 128 else bytes([128 + len(size)]) + size
    return bytes([tag]) + prefix + data


def _integer(value):
    return _der(2, value.to_bytes(value.bit_length() // 8 + 1, "big"))


def _encode_key(key):
    k = key.private_numbers()
    values = (0, k.public_numbers.n, k.public_numbers.e, k.d, k.p, k.q, k.dmp1, k.dmq1, k.iqmp)
    rsa = _der(0x30, b"".join(map(_integer, values)))
    info = _der(0x30, _integer(0) + _der(0x30, _ALGORITHM) + _der(4, rsa))
    data = base64.b64encode(info)
    body = b"\n".join(data[i:i+64] for i in range(0, len(data), 64))
    return b"-----BEGIN PRIVATE KEY-----\n" + body + b"\n-----END PRIVATE KEY-----\n"


class _Reader:
    """Read only the definite-length DER fields used by two-prime keys."""

    def __init__(self, data):
        self.data = data

    def read(self, tag):
        data = self.data
        if len(data) < 2 or data[0] != tag:
            raise ValueError("Invalid DER field")
        length = data[1]
        offset = 2
        if length >= 128:
            count = length - 128
            offset += count
            if not 1 <= count <= 4 or offset > len(data) or not data[2]:
                raise ValueError("Invalid DER length")
            length = int.from_bytes(data[2:offset], "big")
            if length < 128:
                raise ValueError("Non-minimal DER length")
        end = offset + length
        if end > len(data):
            raise ValueError("Truncated DER field")
        self.data = data[end:]
        return data[offset:end]

    def integer(self):
        data = self.read(2)
        if not data or data[0] & 128 or (len(data) > 1 and not data[0] and data[1] < 128):
            raise ValueError("Invalid RSA integer")
        return int.from_bytes(data, "big")

    def finish(self):
        if self.data:
            raise ValueError("Unexpected data in private key")


def _sequence(data):
    outer = _Reader(data)
    inner = _Reader(outer.read(0x30))
    outer.finish()
    if inner.integer() != 0:
        raise ValueError("Unsupported private key version")
    return inner


def load_rsa_key(path: Path) -> RSAPrivateKey:
    """Read unencrypted PKCS #8 or traditional PKCS #1 RSA PEM."""
    lines = path.read_bytes().strip().splitlines()
    # Like the previous PEM reader, consume the first block in a bundle.
    for index, line in enumerate(lines):
        if line.startswith(b"-----BEGIN "):
            lines = lines[index:]
            break
    for index, line in enumerate(lines):
        if line.startswith(b"-----END "):
            lines = lines[:index + 1]
            break
    if lines and (lines[0] == b"-----BEGIN ENCRYPTED PRIVATE KEY-----" or
                  b"Proc-Type: 4,ENCRYPTED" in lines):
        raise TypeError("Encrypted private key requires a password")
    labels = (b"-----BEGIN PRIVATE KEY-----", b"-----BEGIN RSA PRIVATE KEY-----")
    if len(lines) < 3 or lines[0] not in labels or lines[-1] != lines[0].replace(b"BEGIN", b"END"):
        raise ValueError("Invalid private key PEM")
    key = _sequence(base64.b64decode(b"".join(lines[1:-1]), validate=True))
    if lines[0] == labels[0]:
        if key.read(0x30) not in (_ALGORITHM, _ALGORITHM[:-2]):
            raise ValueError("Expected RSA algorithm")
        inner = key.read(4)
        key.finish()
        key = _sequence(inner)
    n, e, d, p, q, dp, dq, inverse = (key.integer() for _ in range(8))
    key.finish()
    if not (p > 2 and q > 2 and p != q and p * q == n and 3 <= e < n and e & 1
            and 0 < d < n and d * e % math.lcm(p - 1, q - 1) == 1
            and dp == d % (p - 1) and dq == d % (q - 1)
            and 0 < inverse < p and inverse * q % p == 1
            and _validate_factors(p, q)):
        raise ValueError("Invalid RSA private key")
    return RSAPrivateKey(RSAPublicNumbers(e, n), d, p, q, dp, dq, inverse)


def _write_key(key, path, *, replace):
    # The temporary file is private and on the same filesystem. Publish it
    # without replacing another server's key during concurrent first starts.
    pem = _encode_key(key)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(pem)
        if replace:
            os.replace(name, path)
        else:
            try:
                os.link(name, path)
            except FileExistsError:
                raise
            except (OSError, NotImplementedError):
                # Filesystems without hard links still support exclusive creation.
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
                with os.fdopen(os.open(path, flags, 0o600), "wb") as out:
                    out.write(pem)
    finally:
        Path(name).unlink(missing_ok=True)


def save_rsa_key(key: RSAPrivateKey, path: Path):
    """Save an unencrypted PKCS #8 key in PEM format."""
    _write_key(key, path, replace=True)


def load_or_generate_rsa_key(path: Path) -> RSAPrivateKey:
    try:
        return load_rsa_key(path)
    except FileNotFoundError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    key = generate_rsa_keypair()
    try:
        _write_key(key, path, replace=False)
    except FileExistsError:
        return load_rsa_key(path)
    return key
