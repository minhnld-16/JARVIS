import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from actions import web_search as web
from core import antigravity_search as cli, gemini


def stream(answer="Fresh answer https://example.com/news", searched=True, status="SUCCESS"):
    events = []
    if searched:
        events.append({"event": "step_update", "step_update": {
            "step_type": "tool", "state": "DONE", "tool_name": "search_web"}})
    events.append({"event": "result", "result": {"status": status, "response": answer}})
    return "\n".join(json.dumps(event) for event in events)


class SearchOrderTests(unittest.TestCase):
    def test_all_answer_modes_use_cli_before_api_and_ddg(self):
        for mode in ("search", "news", "research", "price", "compare"):
            with self.subTest(mode=mode), patch.object(
                gemini, "search_cli", return_value="Fresh result https://example.com"
            ) as anti, patch.object(web, "_gemini_api_search") as api, patch.object(
                web, "_ddg_search") as ddg, patch.object(web, "_ddg_news") as news:
                result = web.web_search({"query": "today", "mode": mode,
                                         "items": ["A", "B"] if mode == "compare" else []})
                self.assertIn("Fresh result", result)
                anti.assert_called_once()
                api.assert_not_called()
                ddg.assert_not_called()
                news.assert_not_called()

    def test_cli_failure_uses_api(self):
        calls = []
        def anti(*args, **kwargs):
            calls.append("anti")
            raise RuntimeError("offline")
        def api(*args, **kwargs):
            calls.append("api")
            return "API result"
        with patch.object(gemini, "search_cli", side_effect=anti), patch.object(
                web, "_gemini_api_search", side_effect=api), patch.object(web, "_ddg_search") as ddg:
            self.assertEqual(web._search("query"), "API result")
            self.assertEqual(calls, ["anti", "api"])
            ddg.assert_not_called()

    def test_both_failures_keep_ddg_for_search_and_news(self):
        for fn, ddg_name in ((web._search, "_ddg_search"), (web._news, "_ddg_news")):
            calls = []
            def anti(*args, **kwargs):
                calls.append("anti")
                raise RuntimeError("offline")
            def api(*args, **kwargs):
                calls.append("api")
                raise RuntimeError("quota")
            def ddg(*args, **kwargs):
                calls.append("ddg")
                return [{"title": "A current headline that is long enough for the news formatter",
                         "url": "https://example.com", "snippet": "today"}]
            with self.subTest(fn=fn.__name__), patch.object(
                    gemini, "search_cli", side_effect=anti), patch.object(
                    web, "_gemini_api_search", side_effect=api), patch.object(
                    web, ddg_name, side_effect=ddg):
                self.assertIn("https://example.com", fn("query"))
                self.assertEqual(calls, ["anti", "api", "ddg"])

    def test_api_quota_cooldown_does_not_skip_account_search(self):
        with patch.object(web, "_gemini_available", return_value=False), patch.object(
                gemini, "search_cli", return_value="Account result"):
            self.assertEqual(web._gemini_search("query"), "Account result")


class CliTests(unittest.TestCase):
    def test_requires_completed_web_search_sources_and_success(self):
        self.assertIn("Fresh answer", cli._parse_output(stream()))
        for output in (stream(searched=False), stream(answer="Unsupported assertion"),
                       stream(status="ERROR"), "invalid json", ""):
            with self.subTest(output=output), self.assertRaises(RuntimeError):
                cli._parse_output(output)

    def test_cached_login_and_restricted_workspace(self):
        completed = Mock(returncode=0, stdout=stream(), stderr="")
        with patch.object(cli, "_executable", return_value="agy.exe"), patch.dict(
                cli.os.environ, {"GEMINI_API_KEY": "unused", "GOOGLE_API_KEY": "unused"}), patch.object(
                cli.subprocess, "run", return_value=completed) as run:
            self.assertIn("Fresh answer", gemini.search_cli("news & $(echo test)", timeout_ms=2000))
            args, kwargs = run.call_args
            command = args[0]
            self.assertEqual(command[0], "agy.exe")
            self.assertIn("news & $(echo test)", command[-1])
            self.assertNotIn("GEMINI_API_KEY", kwargs["env"])
            self.assertNotIn("GOOGLE_API_KEY", kwargs["env"])
            self.assertEqual(kwargs["timeout"], 5)
            self.assertEqual(kwargs["input"], "")
            self.assertFalse(kwargs.get("shell", False))
            self.assertNotEqual(Path(kwargs["cwd"]), Path(__file__).resolve().parents[1])
            settings = json.loads(command[command.index("--settings") + 1])
            self.assertEqual(settings["modelProvider"], "")
            self.assertIn("command(*)", settings["permissions"]["deny"])
            self.assertNotIn("--dangerously-skip-permissions", command)

    def test_timeout_or_nonzero_exit_releases_lock(self):
        for failure in (subprocess.TimeoutExpired("agy", 1),
                        Mock(returncode=1, stdout=stream(), stderr="login required")):
            kwargs = {"side_effect": failure} if isinstance(failure, Exception) else {"return_value": failure}
            with patch.object(cli, "_executable", return_value="agy.exe"), patch.object(
                    cli.subprocess, "run", **kwargs):
                with self.assertRaises((RuntimeError, subprocess.TimeoutExpired)):
                    cli.search("query", timeout_ms=1000)
            self.assertTrue(cli._SEARCH_LOCK.acquire(blocking=False))
            cli._SEARCH_LOCK.release()

    def test_busy_cli_falls_through_without_starting_another_process(self):
        with patch.object(cli, "_executable", return_value="agy.exe"), patch.object(
                cli.subprocess, "run") as run:
            cli._SEARCH_LOCK.acquire()
            try:
                with self.assertRaisesRegex(RuntimeError, "busy"):
                    cli.search("query")
                run.assert_not_called()
            finally:
                cli._SEARCH_LOCK.release()


class TaskSearchOrderTests(unittest.TestCase):
    def setUp(self):
        from core.tasks.tools import TaskTools
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tools = TaskTools(Path(folder.name), ["search_web", "fetch_page"], log=lambda _: None)

    def test_background_research_uses_cli_before_api_and_ddg(self):
        with patch.object(gemini, "search_cli", return_value="Primary source https://example.com/study") as cli_search, patch.object(
                web, "_gemini_api_search") as api, patch.object(web, "_ddg_search") as ddg:
            result = self.tools.execute("search_web", {"query": "research topic", "max_results": 5})
        self.assertIn("https://example.com/study", result)
        self.assertIn("<<<UNTRUSTED", result)
        self.assertIn("up to 5", cli_search.call_args.args[0])
        cli_search.assert_called_once()
        api.assert_not_called()
        ddg.assert_not_called()

    def test_background_search_falls_back_to_api(self):
        with patch.object(gemini, "search_cli", side_effect=RuntimeError("not signed in")), patch.object(
                web, "_gemini_api_search", return_value="API source https://example.com/api") as api, patch.object(
                web, "_ddg_search") as ddg:
            result = self.tools.execute("search_web", {"query": "topic"})
        self.assertIn("https://example.com/api", result)
        api.assert_called_once()
        ddg.assert_not_called()

    def test_failed_backends_use_ddg_and_keep_news_option(self):
        for news, backend in ((False, "_ddg_search"), (True, "_ddg_news")):
            with self.subTest(news=news), patch.object(gemini, "search_cli", side_effect=RuntimeError("busy")), patch.object(
                    web, "_gemini_api_search", side_effect=RuntimeError("offline")), patch.object(
                    web, backend, return_value=[{"title": "Source", "url": "https://example.com/ddg", "snippet": "Evidence"}]) as ddg:
                result = self.tools.execute("search_web", {"query": "topic", "news": news, "max_results": 4})
                self.assertIn("https://example.com/ddg", result)
                ddg.assert_called_once_with("topic", max_results=4)

    def test_missing_source_urls_are_not_accepted(self):
        with patch.object(gemini, "search_cli", side_effect=RuntimeError("offline")), patch.object(
                web, "_gemini_api_search", return_value="Unsourced answer"), patch.object(
                web, "_ddg_search", return_value=[]) as ddg:
            result = self.tools.execute("search_web", {"query": "topic"})
        ddg.assert_called_once()
        self.assertIn("status=failed", result)

    def test_blank_query_does_not_start_a_search(self):
        with patch.object(gemini, "search_cli") as cli_search:
            self.assertIn("status=failed", self.tools.execute("search_web", {"query": " "}))
        cli_search.assert_not_called()


if __name__ == "__main__":
    unittest.main()
