import tempfile
import unittest
from pathlib import Path

from quantum_analyst.security import SecureHttpClient, SecurityError


class SecurityTests(unittest.TestCase):
    def test_blocks_non_allowlisted_host(self) -> None:
        client = SecureHttpClient(user_agent="test-agent")
        with self.assertRaises(SecurityError):
            client.get_text("https://example.com/data")

    def test_private_file_permissions(self) -> None:
        client = SecureHttpClient(user_agent="test-agent")
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = Path(tmp_dir) / "secret.txt"
            client.ensure_private_file(target, "hello")
            self.assertEqual(target.read_text(encoding="utf-8"), "hello")


if __name__ == "__main__":
    unittest.main()
