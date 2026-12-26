import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core import gemini


class ClosingClient:
    """Like the SDK, Models holds the transport, not the owning Client."""

    def __init__(self, transport):
        self.transport = transport
        self.models = SimpleNamespace(generate_content=transport.generate)

    def close(self):
        self.transport.closed = True

    def __del__(self):
        self.close()


class GeminiLifecycleTests(unittest.TestCase):
    def test_rotating_client_stays_alive_through_request_then_closes(self):
        transport = SimpleNamespace(closed=False)

        def generate(**kwargs):
            if transport.closed:
                raise RuntimeError("Cannot send a request, as the client has been closed.")
            return "answer"

        transport.generate = generate
        with patch.object(gemini, "key_pool", return_value=["key"]), patch.object(
                gemini, "api_key", return_value="key"), patch.object(
                gemini, "_raw_client", side_effect=lambda *a: ClosingClient(transport)):
            self.assertEqual(gemini.client().models.generate_content(model="test"), "answer")
        self.assertTrue(transport.closed)

    def test_failed_request_closes_before_key_rotation(self):
        clients = [Mock(), Mock()]
        clients[0].models.generate_content.side_effect = RuntimeError("429 quota")
        clients[1].models.generate_content.return_value = "answer"

        def rotate(*args):
            clients[0].close.assert_called_once()
            return True

        with patch.object(gemini, "key_pool", return_value=["a", "b"]), patch.object(
                gemini, "api_key", side_effect=["a", "b"]), patch.object(
                gemini, "_raw_client", side_effect=clients), patch.object(
                gemini, "rotate_key", side_effect=rotate):
            self.assertEqual(gemini._Rotating(10000).generate_content(model="test"), "answer")
        clients[1].close.assert_called_once()

    def test_total_budget_stops_ladder_and_disables_sdk_retries(self):
        client = Mock()
        client.models.generate_content.side_effect = RuntimeError("request failed")
        with patch.object(gemini, "_provider_rungs", return_value=()), patch.object(
                gemini, "usable_rungs", return_value=["first", "second"]), patch.object(
                gemini, "client", return_value=client), patch.object(
                gemini.time, "monotonic", side_effect=[0, 31]):
            self.assertIsNone(gemini._call_once(
                "query", tier=gemini.SEARCH, key="key", timeout_ms=30000, deadline=40))
        client.models.generate_content.assert_called_once()
        options = client.models.generate_content.call_args.kwargs["config"].http_options
        self.assertEqual(options.timeout, 30000)
        self.assertEqual(options.retry_options.attempts, 1)

    def test_total_budget_is_shared_across_key_rotation(self):
        def failed(*args, **kwargs):
            gemini._errors.key_error = "429 quota"
            self.assertEqual(kwargs["deadline"], 40)

        with patch.object(gemini, "key_pool", return_value=["a", "b"]), patch.object(
                gemini, "api_key", return_value="a"), patch.object(
                gemini, "_call_once", side_effect=failed) as once, patch.object(
                gemini, "rotate_key", return_value=True), patch.object(
                gemini.time, "monotonic", side_effect=[0, 0, 41]):
            self.assertIsNone(gemini.call("query", total_timeout_ms=40000))
        once.assert_called_once()

    def test_search_api_uses_shared_budget_before_ddg_fallback(self):
        from actions import web_search

        with patch.object(gemini, "search_cli", side_effect=RuntimeError("offline")), patch.object(
                gemini, "call", return_value=None) as call, patch.object(
                web_search, "_gemini_available", return_value=True), patch.object(
                web_search, "_ddg_search", return_value=[{
                    "title": "Result", "url": "https://example.com", "snippet": "Evidence"}]):
            self.assertIn("https://example.com", web_search._search("query"))
        self.assertEqual(call.call_args.kwargs["total_timeout_ms"], 40000)


if __name__ == "__main__":
    unittest.main()
