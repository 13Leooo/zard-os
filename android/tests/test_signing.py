"""Signing helper checks, using disposable keys outside the checkout (JDK required)."""
import base64
import importlib.util
import os
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('signing', Path(__file__).resolve().parents[1] / 'tools/signing.py')
signing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(signing)


class SigningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='zard-signing-test-')
        cls.root = Path(cls.temp.name)
        cls.password = secrets.token_urlsafe(32)
        cls.digest = signing.create_key(cls.root / 'original', cls.password)
        cls.blob = base64.b64encode((cls.root / 'original/zard-dev.p12').read_bytes()).decode()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_missing_settings_fail_without_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                signing.prepare(self.root / 'missing')
        self.assertFalse((self.root / 'missing').exists())

    def test_mismatched_certificate_is_rejected_and_key_removed(self):
        with patch.dict(os.environ, {'ZARD_KEYSTORE_BASE64': self.blob,
                                    'ZARD_KEYSTORE_PASSWORD': self.password,
                                    'ZARD_SIGNER_SHA256': '0' * 64}):
            with self.assertRaises(ValueError):
                signing.prepare(self.root / 'wrong')
        self.assertFalse((self.root / 'wrong/zard-dev.p12').exists())

    def test_independent_restores_have_same_certificate(self):
        with patch.dict(os.environ, {'ZARD_KEYSTORE_BASE64': self.blob,
                                    'ZARD_KEYSTORE_PASSWORD': self.password,
                                    'ZARD_SIGNER_SHA256': self.digest}):
            first = signing.prepare(self.root / 'first')
            second = signing.prepare(self.root / 'second')
        self.assertEqual(signing.certificate(first, self.password), self.digest)
        self.assertEqual(signing.certificate(second, self.password), self.digest)
        if os.name != 'nt':
            self.assertEqual(first.stat().st_mode & 0o777, 0o600)
        self.assertFalse((self.root / 'original/password.txt').exists())

    def test_existing_keys_are_not_overwritten(self):
        with self.assertRaises(FileExistsError):
            signing.create_key(self.root / 'original', self.password)

    def test_repository_destination_is_rejected(self):
        with self.assertRaises(ValueError):
            signing.create_key(signing.REPO / 'must-not-exist', self.password)
        self.assertFalse((signing.REPO / 'must-not-exist').exists())


if __name__ == '__main__':
    unittest.main()
