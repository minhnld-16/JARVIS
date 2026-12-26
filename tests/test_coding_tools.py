import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from actions import dev_agent as agent
from core import coding_tools as coding
from core.local_turn import VoiceTurn, current


class CodingToolsTest(unittest.TestCase):
    def test_commands(self):
        for request in (
            "Sử dụng Antigravity để code ra một hệ thống ảo bằng html theo đề cương mô tả",
            "Jarvis, tạo ứng dụng Android bằng Kotlin và Jetpack Compose",
            "Dùng Claude Code xây dựng ứng dụng Flutter",
            "Build a backend in Rust with Axum",
            "Viết app C# WPF dùng SQLite",
            "Tạo API bằng Go",
            "Xây dựng ứng dụng bằng một framework mới",
        ):
            with self.subTest(request=request):
                self.assertEqual(coding.direct_request(request)["mode"], "build")
                self.assertEqual(coding.direct_request(request)["description"], request)
        for request in ("Dùng Claude Code chạy test", "refactor code", "sửa lỗi ứng dụng"):
            self.assertEqual(coding.direct_request(request)["mode"], "improve")
        for request in ("Đừng tạo app", "Tạo app được không?", "Hướng dẫn tạo app", "Viết bài thơ"):
            self.assertIsNone(coding.direct_request(request))
        self.assertEqual(coding.direct_request("xong chưa", True)["mode"], "status")

    def test_claude_after_login_and_missing_artifact(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(agent, "PROJECTS_DIR", Path(tmp)), \
                patch.object(coding.Adapter, "executable", return_value="claude.exe"), \
                patch.object(coding.subprocess, "Popen") as launch:
            proc = launch.return_value
            proc.pid = 123
            proc.returncode = 0
            request = coding.direct_request("Dùng Claude Code tạo app Swift")
            for create in (False, True):
                def communicate(data, timeout):
                    project = launch.call_args.kwargs["cwd"]
                    (project / "README.md").write_text("instructions")
                    if create:
                        (project / "Sources").mkdir()
                        (project / "Sources/main.swift").write_text('print("Hi")')
                    return b'{"result":"finished","is_error":false}', b""
                proc.communicate.side_effect = communicate
                done = threading.Event()
                self.assertIn("[STARTED]", agent.dev_agent(request, speak=lambda _: done.set()))
                self.assertTrue(done.wait(4))
                job = agent._job_snapshot()
                self.assertEqual(job["model"], "Claude Code")
                self.assertEqual(job["status"], "reported" if create else "failed")
                self.assertEqual(job["pid"], 123)
                if create:
                    self.assertIn("main.swift", job["result"])

    def test_docx_brief(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "brief.docx"
            doc = Document()
            doc.add_paragraph("Inventory")
            doc.add_table(1, 1).cell(0, 0).text = "Borrow"
            doc.save(path)
            self.assertEqual(coding.project_brief("Tạo app", path), "")
            result = coding.project_brief("Tạo app theo đề cương", path)
            self.assertIn("Inventory", result)
            self.assertIn("Borrow", result)

    def test_voice_precedence(self):
        for text, expected in [
            ("Sửa lỗi rồi test", "codex"),
            ("Jarvis dùng Anti Gravity kiểm thử", "antigravity"),
            ("Dùng Claude Code sửa tích hợp Codex", "claude"),
            ("Chuyển sang Code X kiểm tra", "codex"),
            ("Chạy test bằng cloud code", "claude"),
        ]:
            with self.subTest(text=text):
                self.assertEqual(coding.select("ignored", "antigravity", text), expected)
        with self.assertRaises(ValueError):
            coding.select("Dùng Claude Code hoặc dùng Codex")
        self.assertEqual(coding.select("Sửa plugin Claude Code"), "codex")
        self.assertEqual(coding.select("Không dùng Codex, dùng Claude Code"), "claude")
        with self.assertRaises(ValueError):
            coding.select("test", "unknown")

    def test_extension(self):
        extra = coding.Adapter("Example", ("ex ample",), "example.exe", ("run",))
        with patch.dict(coding.TOOLS, example=extra):
            self.assertEqual(coding.select("", "", "Dùng Ex Ample viết code"), "example")

    def test_cli_errors(self):
        for key, code, out, err in [
            ("claude", 1, b'{"api_error":"no_credential"}', b""),
            ("claude", 0, b'{"permission_denials":[{}],"result":"ok"}', b""),
            ("codex", 1, b"ok", b"failed"),
            ("antigravity", 0, b"ok", b"tool denied"),
            ("codex", 0, b"", b""),
        ]:
            with self.subTest(key=key), patch.object(coding.Adapter, "executable", return_value="cli"), \
                    patch.object(coding.subprocess, "Popen") as launch:
                launch.return_value.communicate.return_value = out, err
                launch.return_value.returncode = code
                with self.assertRaises(RuntimeError):
                    coding.execute(key, ".", "test")
                launch.assert_called_once()
                self.assertFalse(launch.call_args.kwargs["shell"])

    def test_job(self):
        turn = VoiceTurn()
        turn.update("Dùng Claude Code chạy test", True)
        token = current.set(turn)
        finished = threading.Event()
        release = threading.Event()
        spoken = Mock(side_effect=lambda text: finished.set())

        def fake(*args, **kwargs):
            release.wait(3)
            return "2 tests passed"

        try:
            with tempfile.TemporaryDirectory() as folder, patch.object(coding, "execute", side_effect=fake) as run:
                request = dict(description="test", folder=folder, tool="codex")
                self.assertIn("[STARTED]", agent.dev_agent(request, speak=spoken))
                self.assertNotIn("[STARTED]", agent.dev_agent(request))
                self.assertIn("Claude Code", agent.dev_agent({"mode": "status"}))
                release.set()
                self.assertTrue(finished.wait(4))
                run.assert_called_once_with("claude", Path(folder).resolve(), "test", progress=unittest.mock.ANY)
                self.assertIn("2 tests passed", spoken.call_args.args[0])
                self.assertEqual(agent._job_snapshot()["status"], "reported")
        finally:
            release.set()
            current.reset(token)

    def test_missing_folder(self):
        with patch.object(coding, "execute") as run:
            self.assertNotIn("[STARTED]", agent.dev_agent({"mode": "improve", "description": "test"}))
            run.assert_not_called()
