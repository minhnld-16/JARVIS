"""Vault integration using disposable data, never the user's real vault."""
from concurrent.futures import ThreadPoolExecutor
import asyncio
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

from plugins import secret_vault as vault


class SecretVaultTests(unittest.TestCase):
    def setUp(self):
        pending = patch.object(vault, "_pending_code", None)
        pending.start()
        self.addCleanup(pending.stop)
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        for name, value in (("DATA_DIR", root), ("VAULT_FILE", root / "vault.bin"),
                            ("LOCK_FILE", root / "lock.json")):
            patcher = patch.object(vault, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        vault.run({"action": "setup", "code": "test phrase"})

    def test_secrets_are_encrypted_and_require_code_each_time(self):
        secret = "A private integration test story."
        vault.run({"action": "add_story", "code": "test phrase", "text": secret})
        self.assertNotIn(secret, vault.VAULT_FILE.read_text())
        self.assertNotIn("test phrase", vault.VAULT_FILE.read_text())
        self.assertIn(secret, vault.run({"action": "story", "code": "test phrase"}))
        self.assertNotIn(secret, vault.run({"action": "story"}))
        self.assertNotIn(secret, vault.run({"action": "status"}))

    def test_three_wrong_codes_lock_even_the_correct_code(self):
        vault.run({"action": "add_story", "code": "test phrase", "text": "hidden"})
        for _ in range(3):
            self.assertIn("wrong", vault.run({"action": "story", "code": "incorrect"}))
        result = vault.run({"action": "story", "code": "test phrase"})
        self.assertIn("locked", result)
        self.assertNotIn("hidden", result)

    def test_concurrent_writes_keep_both_stories(self):
        def add(number):
            return vault.run({"action": "add_story", "code": "test phrase",
                              "text": f"entry {number}"})
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(add, range(2)))
        self.assertTrue(all("saved" in result for result in results))
        result = vault.run({"action": "story", "code": "test phrase"})
        self.assertIn("entry 0", result)
        self.assertIn("entry 1", result)

    def test_change_code_preserves_data_and_rejects_old_code(self):
        vault.run({"action": "add_lover", "code": "test phrase", "lover": "Test name"})
        vault.run({"action": "change_code", "code": "test phrase", "new_code": "new phrase"})
        self.assertNotIn("Test name", vault.run({"action": "lovers", "code": "test phrase"}))
        self.assertIn("Test name", vault.run({"action": "lovers", "code": "new phrase"}))

    def test_wipe_requires_confirmation_and_invalid_parameters_never_raise(self):
        self.assertIn("confirm", vault.run({"action": "wipe"}))
        self.assertTrue(vault.VAULT_FILE.exists())
        self.assertIn("failed", vault.run("invalid"))
        self.assertIn("wiped", vault.run({"action": "wipe", "confirm": "yes"}))
        self.assertFalse(vault.VAULT_FILE.exists())

    def test_leading_zero_code_can_be_verified_after_setup(self):
        vault.run({"action": "wipe", "confirm": "yes"})
        vault.run({"action": "setup", "code": "0000"})
        parameters = vault.claim_typed_code("0000")
        self.assertEqual(parameters, {"action": "verify", "code": "0000"})
        self.assertIn("code_valid=true", vault.run(parameters))
        self.assertIsNone(vault.claim_typed_code("0000"))
        self.assertIn("code_valid=true", vault.run({"action": "status", "code": "0000"}))
        self.assertIn("string", vault.run({"action": "verify", "code": 0}))

    def test_verification_does_not_unlock_future_secret_requests(self):
        vault.run({"action": "add_story", "code": "test phrase", "text": "hidden story"})
        self.assertIn("code_valid=true", vault.run({"action": "verify", "code": "test phrase"}))
        self.assertNotIn("hidden story", vault.run({"action": "story"}))

    def test_pending_code_only_resumes_same_desktop_once(self):
        desktop = object()
        vault.run({"action": "story"}, player=desktop)
        self.assertIsNone(vault.claim_typed_code("2026", player=object()))
        self.assertIsNone(vault.claim_typed_code("ordinary chat", player=desktop))
        parameters = vault.claim_typed_code("2026", player=desktop)
        self.assertEqual(parameters, {"action": "story", "code": "2026"})
        self.assertIsNone(vault.claim_typed_code("2026", player=desktop))

    def test_expired_or_remote_code_question_does_not_capture_local_reply(self):
        from core import phonegate
        vault._pending_code = None
        with phonegate.origin(123):
            vault.run({"action": "story"})
        self.assertIsNone(vault.claim_typed_code("2026"))
        vault.run({"action": "story"})
        vault._pending_code["until"] = 0
        self.assertIsNone(vault.claim_typed_code("2026"))

    def test_desktop_numeric_reply_checks_plugin_before_model_reply(self):
        from main import JarvisLive
        from core import confirm, phonegate
        ui = Mock()
        vault.run({"action": "wipe", "confirm": "yes"}, player=ui)
        vault.run({"action": "setup", "code": "0000"}, player=ui)
        registry = Mock()
        registry.has.return_value = True
        registry.run.side_effect = lambda name, parameters, player=None: vault.run(parameters, player=player)
        session = SimpleNamespace(send_client_content=AsyncMock())
        state = SimpleNamespace(_loop=object(), session=session, _wake_enabled=False,
                                _confirmation_chat=None, ui=ui, _plugin_registry=registry,
                                _presence=Mock())
        state._verify_typed_vault_code = lambda p: JarvisLive._verify_typed_vault_code(state, p)
        with phonegate.origin(None), patch.object(confirm, "reply", return_value=False), \
             patch("main.asyncio.run_coroutine_threadsafe", side_effect=lambda coro, loop: asyncio.run(coro)):
            JarvisLive._on_text_command(state, "0000")
        registry.run.assert_called_once_with("secret_vault", {"action": "verify", "code": "0000"}, player=ui)
        text = session.send_client_content.call_args.kwargs["turns"]["parts"][0]["text"]
        self.assertIn("code_valid=true", text)
        self.assertNotIn("0000", text)


if __name__ == "__main__":
    unittest.main()
