"""Server key and revision-243 login wire compatibility. All keys are ephemeral."""

import base64
from collections import Counter
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from net import rsa
from net.crypto import (
    CLIENT_KEY_LENGTH, PUBLIC_EXPONENT, IsaacRandom, generate_rsa_keypair,
    get_modulus_hex, load_or_generate_rsa_key, load_rsa_key, rsa_decrypt_raw,
    save_rsa_key, xtea_decrypt,
)


class ServerKeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = generate_rsa_keypair()

    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "key.pem"

    def test_first_start_restart_and_separate_installation(self):
        path = self.path.parent / "new" / "key.pem"
        first = load_or_generate_rsa_key(path)
        self.assertEqual(first.key_size, CLIENT_KEY_LENGTH)
        self.assertEqual(first.public_key().public_numbers().e, PUBLIC_EXPONENT)
        self.assertEqual(len(get_modulus_hex(first)), 256)
        if os.name == "posix":
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        with patch("net.rsa.generate_rsa_keypair", side_effect=AssertionError):
            self.assertEqual(load_or_generate_rsa_key(path).private_numbers(), first.private_numbers())
        self.assertNotEqual(get_modulus_hex(load_or_generate_rsa_key(self.path)), get_modulus_hex(first))

    def test_concurrent_first_start_uses_one_key(self):
        with ThreadPoolExecutor(3) as pool:
            keys = list(pool.map(load_or_generate_rsa_key, [self.path] * 3))
        self.assertTrue(all(key.private_numbers() == load_rsa_key(self.path).private_numbers() for key in keys))
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_filesystem_without_hard_links(self):
        with patch("net.rsa.os.link", side_effect=NotImplementedError):
            first = load_or_generate_rsa_key(self.path)
        self.assertEqual(load_rsa_key(self.path).private_numbers(), first.private_numbers())

    def test_pkcs8_and_traditional_pem(self):
        save_rsa_key(self.key, self.path)
        lines = self.path.read_bytes().splitlines()
        self.assertEqual(lines[0], b"-----BEGIN PRIVATE KEY-----")
        self.assertEqual(lines[-1], b"-----END PRIVATE KEY-----")
        self.assertTrue(all(len(line) == 64 for line in lines[1:-2]))
        self.path.write_bytes(b"\r\n".join(lines))
        self.assertEqual(load_rsa_key(self.path).private_numbers(), self.key.private_numbers())
        # A 1024-bit PKCS #8 envelope has a two-byte outer and OCTET STRING length.
        der = base64.b64decode(b"".join(lines[1:-1]), validate=True)
        self.assertTrue(der.startswith(b"\x30\x82"))
        self.assertEqual(der[4:24], bytes.fromhex("020100 300d06092a864886f70d0101010500 0482"))
        self.assertEqual(int.from_bytes(der[24:26], "big"), len(der) - 26)
        self.path.write_bytes(b"-----BEGIN RSA PRIVATE KEY-----\n" + base64.encodebytes(der[26:])
                              + b"-----END RSA PRIVATE KEY-----\n")
        self.assertEqual(load_rsa_key(self.path).private_numbers(), self.key.private_numbers())

    def test_malformed_keys_are_not_replaced(self):
        save_rsa_key(self.key, self.path)
        header, *body, footer = self.path.read_bytes().splitlines()
        valid = base64.b64decode(b"".join(body))
        for bad in (b"", b"bad", valid[:-1], valid + b"x", valid[:10] + b"\xff" + valid[11:],
                    valid[:-1] + bytes([valid[-1] ^ 1]), b"\x30\x80\x00\x00"):
            self.path.write_bytes(b"\n".join((header, base64.b64encode(bad), footer)))
            before = self.path.read_bytes()
            with self.assertRaises(ValueError):
                load_or_generate_rsa_key(self.path)
            self.assertTrue(self.path.read_bytes() == before)
        for bad in (b"", b"not a key", header + b"\n!\n" + footer, header + b"\nAAAA"):
            self.path.write_bytes(bad)
            with self.assertRaises(ValueError):
                load_or_generate_rsa_key(self.path)
            self.assertEqual(self.path.read_bytes(), bad)

    def test_inconsistent_parameters_rejected(self):
        save_rsa_key(self.key, self.path)
        header, *body, footer = self.path.read_bytes().splitlines()
        der = base64.b64decode(b"".join(body))
        numbers = self.key.private_numbers()
        for name in ("p", "q", "d", "dmp1", "dmq1", "iqmp"):
            with self.subTest(field=name):
                value = getattr(numbers, name)
                encoded = value.to_bytes((value.bit_length() + 7) // 8, "big")
                self.assertEqual(der.count(encoded), 1)
                damaged = der.replace(encoded, encoded[:-1] + bytes([encoded[-1] ^ 2]))
                self.path.write_bytes(b"\n".join((header, base64.b64encode(damaged), footer)))
                with self.assertRaises(ValueError):
                    load_rsa_key(self.path)

    def test_encrypted_key_requires_password(self):
        self.path.write_bytes(b"-----BEGIN ENCRYPTED PRIVATE KEY-----\nAA==\n-----END ENCRYPTED PRIVATE KEY-----")
        with self.assertRaises(TypeError):
            load_or_generate_rsa_key(self.path)

    def test_failed_save_preserves_previous_key(self):
        save_rsa_key(self.key, self.path)
        with patch("net.rsa.os.replace", side_effect=PermissionError), self.assertRaises(PermissionError):
            save_rsa_key(self.key, self.path)
        self.assertEqual(load_rsa_key(self.path).private_numbers(), self.key.private_numbers())
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def parallel(self, workers):
        pool = self.enterContext(ThreadPoolExecutor(1))
        self.enterContext(patch.multiple(rsa, _WORKERS=workers, _LOGIN_POOL=pool))

    def test_parallel_rounds_are_complete_for_each_factor(self):
        save_rsa_key(self.key, self.path)
        self.parallel(3)
        with patch.object(rsa, "_check_bases", wraps=rsa._check_bases) as checks:
            for op in (generate_rsa_keypair, lambda: load_rsa_key(self.path)):
                checks.reset_mock()
                key = op()
                totals = Counter()
                for call in checks.call_args_list:
                    n, count = call.args
                    totals[n] += count
                self.assertEqual(totals[key.p], 64)
                self.assertEqual(totals[key.q], 64)

    def test_failed_parallel_check_never_accepts_existing_key(self):
        save_rsa_key(self.key, self.path)
        self.parallel(4)
        with (
            patch.object(rsa, "_check_bases", side_effect=lambda n, count: n != self.key.q),
            self.assertRaises(ValueError),
        ):
            load_or_generate_rsa_key(self.path)
        self.assertEqual(load_rsa_key(self.path), self.key)

    def test_parallel_validation_keeps_each_factors_round_count(self):
        self.parallel(3)
        small, large = self.key.p, (1 << 2048) + 1
        with patch.object(rsa, "_check_bases", return_value=True) as check:
            self.assertTrue(rsa._validate_factors(small, large))
        totals = Counter()
        for call in check.call_args_list:
            factor, rounds = call.args
            totals[factor] += rounds
        self.assertEqual(totals, {small: 64, large: 128})

    def test_validation_error_is_not_mistaken_for_an_empty_queue(self):
        self.parallel(3)
        save_rsa_key(self.key, self.path)
        with patch.object(rsa, "_check_bases", side_effect=IndexError), self.assertRaises(IndexError):
            load_or_generate_rsa_key(self.path)
        self.assertEqual(load_rsa_key(self.path), self.key)

    def test_completed_worker_failure_is_checked_after_local_success(self):
        self.parallel(2)
        worker = Future()
        worker.set_exception(OSError("worker failed"))
        with (
            patch.object(ThreadPoolExecutor, "submit", return_value=worker),
            patch.object(rsa, "_check_bases", return_value=True),
            self.assertRaisesRegex(OSError, "worker failed"),
        ):
            rsa._validate_factors(self.key.p, self.key.q)

    def test_startup_workers_are_released_before_login(self):
        self.parallel(3)
        pools = [ThreadPoolExecutor(3), ThreadPoolExecutor(3)]
        with patch.object(rsa, "ThreadPoolExecutor", side_effect=pools):
            key = load_or_generate_rsa_key(self.path)
            self.assertEqual(load_rsa_key(self.path), key)
        for pool in pools:
            with self.assertRaises(RuntimeError):
                pool.submit(int, 1)
        self.assertEqual(rsa_decrypt_raw(b"\x01", key), b"\x01")

    def test_parallel_worker_failure_propagates(self):
        save_rsa_key(self.key, self.path)
        self.parallel(2)
        with (
            patch.object(rsa, "_check_bases", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            load_or_generate_rsa_key(self.path)
        self.assertEqual(load_rsa_key(self.path), self.key)

    def test_parallel_odd_key_width_and_serial_round_trip(self):
        self.parallel(3)
        key = generate_rsa_keypair(1025)
        self.assertEqual(key.key_size, 1025)
        save_rsa_key(key, self.path)
        with patch.multiple(rsa, _WORKERS=1, _LOGIN_POOL=None):
            self.assertEqual(load_rsa_key(self.path), key)
            cipher = pow(42, PUBLIC_EXPONENT, key.public_key().n).to_bytes(129, "big")
            self.assertEqual(rsa_decrypt_raw(cipher, key), b"*")
        self.assertEqual(rsa_decrypt_raw(cipher, key), b"*")

    def test_worker_failure_cannot_publish_a_partial_key(self):
        self.parallel(3)
        with patch.object(rsa, "_screen", side_effect=OSError), self.assertRaises(OSError):
            load_or_generate_rsa_key(self.path)
        self.assertFalse(self.path.exists())

    def test_simultaneous_decryptions_share_only_immutable_key_state(self):
        self.parallel(2)
        n = self.key.public_key().n

        def decrypt(i):
            return rsa_decrypt_raw(pow(i, PUBLIC_EXPONENT, n).to_bytes(128, "big"), self.key)

        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(list(pool.map(decrypt, range(1, 129))), [bytes([i]) for i in range(1, 129)])

    def test_queued_operation_is_reclaimed_when_workers_are_busy(self):
        queued = Future()
        block = pow(42, PUBLIC_EXPONENT, self.key.public_key().n).to_bytes(128, "big")
        with patch.object(rsa, "_LOGIN_POOL") as pool:
            pool.submit.return_value = queued
            with patch.object(queued, "result", side_effect=AssertionError("waited on pending job")):
                self.assertEqual(rsa_decrypt_raw(block, self.key), b"*")
        self.assertTrue(queued.cancelled())

    def test_fresh_blinding_and_failed_result_check(self):
        key = self.key
        block = pow(42, PUBLIC_EXPONENT, key.public_key().n).to_bytes(128, "big")
        self.parallel(2)
        with patch.object(rsa.secrets, "randbelow", wraps=rsa.secrets.randbelow) as random:
            for _ in range(2):
                self.assertEqual(rsa_decrypt_raw(block, key), b"*")
            self.assertGreaterEqual(random.call_count, 2)
        broken = replace(key, dmp1=0)
        with self.assertRaisesRegex(ValueError, "verification failed"):
            rsa_decrypt_raw(block, broken)

    def test_no_smaller_generated_keys(self):
        with self.assertRaises(ValueError):
            generate_rsa_keypair(1008)

    def test_raw_rsa_wire_bytes(self):
        n = int(get_modulus_hex(self.key), 16)
        for plain in (b"", b"\0", b"\0\0\x01login\0", b"\xff" * 127, (n - 1).to_bytes(128, "big")):
            cipher = pow(int.from_bytes(plain, "big"), PUBLIC_EXPONENT, n)
            for value in (cipher, cipher + n):
                self.assertEqual(rsa_decrypt_raw(value.to_bytes(129, "big"), self.key), plain.lstrip(b"\0"))

    def test_isaac_and_xtea_vectors(self):
        isaac = IsaacRandom([1, 2, 3, 4])
        self.assertEqual([isaac.next_int() for _ in range(6)],
                         [3673720382, 1957022519, 2949967219, 2273082436, 2412264859, 1616913581])
        block = bytes.fromhex("dee9d4d8f7131ed9")
        self.assertEqual(xtea_decrypt(block + b"tail", [0] * 4), bytes(8) + b"tail")
