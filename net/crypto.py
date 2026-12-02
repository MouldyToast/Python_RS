"""
Cryptographic primitives for the offline game server.
- RSA key generation & decrypt
- ISAAC stream cipher
- XTEA block cipher decrypt
"""
import os
import struct
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.asymmetric.rsa import (
    RSAPrivateKey,
    generate_private_key,
)
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend
import logging

logger = logging.getLogger("rsprox.crypto")

# RS uses 0x10001 as the public exponent
PUBLIC_EXPONENT = 0x10001
# The RS client uses 1008-bit keys, but the `cryptography` library requires
# minimum 1024 bits. We generate 1024 and truncate the modulus hex when patching
# the binary (the patcher handles length matching).
CLIENT_KEY_LENGTH = 1024


def generate_rsa_keypair(bits: int = CLIENT_KEY_LENGTH) -> RSAPrivateKey:
    """Generate an RSA keypair of the given bit length."""
    return generate_private_key(
        public_exponent=PUBLIC_EXPONENT,
        key_size=bits,
        backend=default_backend(),
    )


def save_rsa_key(key: RSAPrivateKey, path: Path):
    """Save RSA private key in PEM format."""
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    path.write_bytes(pem)


def load_rsa_key(path: Path) -> RSAPrivateKey:
    """Load RSA private key from PEM file."""
    pem = path.read_bytes()
    return serialization.load_pem_private_key(pem, password=None, backend=default_backend())


def load_or_generate_rsa_key(path: Path) -> RSAPrivateKey:
    """Load existing RSA key or generate and save a new one."""
    if path.exists():
        return load_rsa_key(path)
    key = generate_rsa_keypair()
    path.parent.mkdir(parents=True, exist_ok=True)
    save_rsa_key(key, path)
    return key


def get_modulus_hex(key: RSAPrivateKey) -> str:
    """Get the RSA modulus as a lowercase hex string."""
    pub = key.public_key().public_numbers()
    return format(pub.n, "x")


def rsa_decrypt_raw(ciphertext: bytes, key: RSAPrivateKey) -> bytes:
    """
    Raw RSA decryption (no padding) — the way RS does it.
    ciphertext is treated as a big-endian integer, raised to d mod n.
    """
    priv = key.private_numbers()
    c = int.from_bytes(ciphertext, "big")
    n = priv.public_numbers.n
    d = priv.d
    m = pow(c, d, n)
    # Convert back to bytes, sized to key length
    byte_len = (n.bit_length() + 7) // 8
    return m.to_bytes(byte_len, "big").lstrip(b"\x00")


# ---------------------------------------------------------------------------
# ISAAC stream cipher
# ---------------------------------------------------------------------------
class IsaacRandom:
    """
    ISAAC pseudo-random number generator, used by RS as a stream cipher
    for opcode encryption after login.
    """

    def __init__(self, seed: list[int], label: str = "isaac"):
        self.label = label      # e.g. "jesse:encode" — shows up in every next_int() log line
        self.call_count = 0
        self.rsl = [0] * 256
        self.mem = [0] * 256
        self.a = 0
        self.b = 0
        self.c = 0
        self.idx = 256  # force generation on first call

        for i, s in enumerate(seed):
            self.rsl[i] = s
        self._init()

    def _init(self):
        M = self._mask
        a = b = c = d = e = f = g = h = 0x9E3779B9  # golden ratio
        # scramble
        for _ in range(4):
            a, b, c, d, e, f, g, h = self._mix(a, b, c, d, e, f, g, h)

        for i in range(0, 256, 8):
            a = M(a + self.rsl[i])
            b = M(b + self.rsl[i + 1])
            c = M(c + self.rsl[i + 2])
            d = M(d + self.rsl[i + 3])
            e = M(e + self.rsl[i + 4])
            f = M(f + self.rsl[i + 5])
            g = M(g + self.rsl[i + 6])
            h = M(h + self.rsl[i + 7])
            a, b, c, d, e, f, g, h = self._mix(a, b, c, d, e, f, g, h)
            self.mem[i] = a
            self.mem[i + 1] = b
            self.mem[i + 2] = c
            self.mem[i + 3] = d
            self.mem[i + 4] = e
            self.mem[i + 5] = f
            self.mem[i + 6] = g
            self.mem[i + 7] = h

        for i in range(0, 256, 8):
            a = M(a + self.mem[i])
            b = M(b + self.mem[i + 1])
            c = M(c + self.mem[i + 2])
            d = M(d + self.mem[i + 3])
            e = M(e + self.mem[i + 4])
            f = M(f + self.mem[i + 5])
            g = M(g + self.mem[i + 6])
            h = M(h + self.mem[i + 7])
            a, b, c, d, e, f, g, h = self._mix(a, b, c, d, e, f, g, h)
            self.mem[i] = a
            self.mem[i + 1] = b
            self.mem[i + 2] = c
            self.mem[i + 3] = d
            self.mem[i + 4] = e
            self.mem[i + 5] = f
            self.mem[i + 6] = g
            self.mem[i + 7] = h

        self._generate()

    @staticmethod
    def _mask(x: int) -> int:
        return x & 0xFFFFFFFF

    def _mix(self, a, b, c, d, e, f, g, h):
        M = self._mask
        a = M(a ^ (b << 11)); d = M(d + a); b = M(b + c)
        b = M(b ^ (c >> 2));  e = M(e + b); c = M(c + d)
        c = M(c ^ (d << 8));  f = M(f + c); d = M(d + e)
        d = M(d ^ (e >> 16)); g = M(g + d); e = M(e + f)
        e = M(e ^ (f << 10)); h = M(h + e); f = M(f + g)
        f = M(f ^ (g >> 4));  a = M(a + f); g = M(g + h)
        g = M(g ^ (h << 8));  b = M(b + g); h = M(h + a)
        h = M(h ^ (a >> 9));  c = M(c + h); a = M(a + b)
        return a, b, c, d, e, f, g, h

    def _generate(self):
        M = self._mask
        self.c = M(self.c + 1)
        self.b = M(self.b + self.c)
        for i in range(256):
            x = self.mem[i]
            mod = i % 4
            if mod == 0:
                self.a = M(self.a ^ (self.a << 13))
            elif mod == 1:
                self.a = M(self.a ^ (self.a >> 6))
            elif mod == 2:
                self.a = M(self.a ^ (self.a << 2))
            else:
                self.a = M(self.a ^ (self.a >> 16))
            self.a = M(self.mem[(i + 128) % 256] + self.a)
            y = M(self.mem[(x >> 2) & 255] + self.a + self.b)
            self.mem[i] = y
            self.b = M(self.mem[(y >> 10) & 255] + x)
            self.rsl[i] = self.b

    def next_int(self) -> int:
        """Return next pseudo-random 32-bit integer."""
        if self.idx == 0:
            self._generate()
            self.idx = 256
        self.idx -= 1
        value = self.rsl[self.idx]
        self.call_count += 1
        logger.debug(
            f"[ISAAC:{self.label}] call=#{self.call_count} "
            f"value={value} low_byte=0x{value & 0xFF:02x}"
        )
        return value


class StreamCipherPair:
    """Holds encode (server→client) and decode (client→server) ciphers."""
    def __init__(self, encode_cipher, decode_cipher):
        self.encode = encode_cipher
        self.decode = decode_cipher


# ---------------------------------------------------------------------------
# XTEA block cipher
# ---------------------------------------------------------------------------
XTEA_ROUNDS = 32
XTEA_DELTA = 0x9E3779B9
XTEA_MASK = 0xFFFFFFFF


def _xtea_decrypt_block(v0: int, v1: int, key: list[int]) -> tuple[int, int]:
    s = (XTEA_DELTA * XTEA_ROUNDS) & XTEA_MASK
    for _ in range(XTEA_ROUNDS):
        v1 = (v1 - ((((v0 << 4) ^ (v0 >> 5)) + v0) ^ (s + key[(s >> 11) & 3]))) & XTEA_MASK
        s = (s - XTEA_DELTA) & XTEA_MASK
        v0 = (v0 - ((((v1 << 4) ^ (v1 >> 5)) + v1) ^ (s + key[s & 3]))) & XTEA_MASK
    return v0, v1


def xtea_decrypt(data: bytes, key: list[int]) -> bytes:
    """Decrypt data using XTEA with the given 4-int key. Data length must be multiple of 8."""
    result = bytearray()
    block_count = len(data) // 8
    for i in range(block_count):
        offset = i * 8
        v0, v1 = struct.unpack(">II", data[offset:offset + 8])
        v0, v1 = _xtea_decrypt_block(v0, v1, key)
        result.extend(struct.pack(">II", v0, v1))
    # Append any trailing bytes that don't form a full block
    remainder = len(data) % 8
    if remainder:
        result.extend(data[block_count * 8:])
    return bytes(result)

def xtea_encrypt(data: bytes, key: list[int]) -> bytes:
    """Encrypt complete XTEA blocks for a native login payload."""
    if len(data) % 8:
        raise ValueError("XTEA data must contain complete blocks")
    result = bytearray()
    for v0, v1 in struct.iter_unpack(">II", data):
        total = 0
        for _ in range(XTEA_ROUNDS):
            v0 = (v0 + ((((v1 << 4) ^ (v1 >> 5)) + v1) ^ (total + key[total & 3]))) & XTEA_MASK
            total = (total + XTEA_DELTA) & XTEA_MASK
            v1 = (v1 + ((((v0 << 4) ^ (v0 >> 5)) + v0) ^ (total + key[(total >> 11) & 3]))) & XTEA_MASK
        result.extend(struct.pack(">II", v0, v1))
    return bytes(result)
