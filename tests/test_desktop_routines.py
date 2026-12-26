"""Regression tests for native desktop tasks. No real user input."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core import appidentity, desktop_routines as routines, local_turn
from core.desktop import DesktopError
from core.desktop_routines import Task, VisualTask, match_request


class Routing(unittest.TestCase):
    def test_exact_apps(self):
        apps = [SimpleNamespace(name=name) for name in ("Antigravity", "Antigravity IDE", "Paint", "Calculator")]
        with patch("core.installed_apps.catalog", return_value=apps):
            self.assertEqual(match_request("Mở ứng dụng Anti Gravity"), Task("Antigravity"))
            self.assertEqual(match_request("Mở ứng dụng Antigravity IDE"), Task("Antigravity IDE"))
            self.assertIsNone(match_request("Mở ứng dụng Gravity"))
            self.assertEqual(match_request("Đóng ứng dụng Paint đang thu nhỏ"), Task("Paint", action="close"))
            self.assertEqual(match_request("Thu nhỏ Calculator"), Task("Calculator", action="minimize"))

    def test_typed_and_dictated(self):
        for phrase in ('Mở ChatGPT trên Google và tự điền prompt "Chào bạn!" trong khung chat',
                       'Mở ChatGPT trên Chrome và nhập prompt là Chào bạn!, không gửi'):
            self.assertTrue(local_turn.desktop_request(phrase))
            self.assertEqual(match_request(phrase), Task("Google Chrome", "chatgpt", "Chào bạn!"))
        self.assertTrue(match_request("Mở Gemini web và nhập prompt bất kỳ").text)
        self.assertIsNone(match_request('Mở ChatGPT và nhập "xin chào" rồi gửi'))
        self.assertIsNone(match_request("game màu trắng á"))
        self.assertIsNone(match_request('Mở ChatGPT và nhập "a\nb"'))

    def test_youtube_search_and_play_are_separate(self):
        spoken = "Tìm video về Hệ Mặt Trời trên YouTube"
        self.assertTrue(local_turn.desktop_request(spoken))
        self.assertEqual(match_request(spoken), Task("Google Chrome","youtube","Hệ Mặt Trời",search=True))
        play = match_request('Tìm video "Hệ Mặt Trời" trên YouTube rồi cuộn, phát video và quay lại')
        self.assertTrue(play.search and play.play_back)
        self.assertIsNone(match_request('Tìm video "ví dụ" trên YouTube rồi đăng bình luận'))

    def test_tab_requests(self):
        for phrase in ("Tắt bớt tab trong trình duyệt", "Đóng tab trống trên Chrome"):
            self.assertTrue(local_turn.desktop_request(phrase))
            self.assertEqual(match_request(phrase).action, "trim")
        self.assertIsNone(match_request("Đóng tất cả các tab đang làm việc"))

    def test_domain_verification(self):
        self.assertEqual(routines._domain("https://www.youtube.com/results?search_query=1"), "youtube.com")
        self.assertNotEqual(routines._domain("https://chatgpt.com.other.test/"), "chatgpt.com")
        self.assertNotEqual(routines._domain("https://chatgpt.com@other.test/"), "chatgpt.com")
        self.assertNotEqual(routines._domain("http://chatgpt.com/"), "chatgpt.com")

    def test_no_ambiguous_editors(self):
        editor = {"name":"Hỏi ChatGPT","aid":""}
        self.assertIs(routines._editor("chatgpt", [editor]), editor)
        self.assertIsNone(routines._editor("chatgpt", [editor, editor]))
        self.assertIsNone(routines._editor("gemini", [{"name":"Gemini password","aid":"password"}]))

    def test_append_requires_known_original(self):
        task = match_request('Mở ChatGPT trên Chrome và viết thêm " Mới." vào sau bản nháp "Gốc.", không gửi')
        self.assertEqual(task.previous, "Gốc.")
        self.assertEqual(task.text, " Mới.")


class Guards(unittest.TestCase):
    def test_no_process_termination_on_windows(self):
        match = SimpleNamespace(pid=12345, is_self=False)
        with patch.object(appidentity, "_OS", "Windows"), patch.object(appidentity,"own_pids",return_value=set()), \
                patch.object(appidentity,"own_exes",return_value=set()), \
                patch.object(appidentity, "_post_close_windows", return_value=0), \
                patch.object(appidentity.psutil,"Process") as process:
            process.return_value.exe.return_value = "paint.exe"
            self.assertFalse(appidentity.request_close(match)[0])
            process.return_value.terminate.assert_not_called()

    def test_choose_single_window_only(self):
        step = VisualTask(Mock(), Task("Paint",action="close"))
        with patch("core.screenview.taskbar_windows",return_value=[{"process":"mspaint.exe"}]*2), \
                patch.object(appidentity,"raise_hwnd") as restore:
            with self.assertRaises(DesktopError):
                step.window_action()
            restore.assert_not_called()

    def test_last_tab_preserved(self):
        step = VisualTask(Mock(), Task("Google Chrome",action="trim"))
        step.require_chrome = Mock()
        step.inspect = Mock(return_value={"1":{"blank": True, "selected":True}})
        step.send = Mock()
        self.assertIn("closed 0", step.tab_action())
        step.send.assert_not_called()

    def test_existing_content_preserved(self):
        step = VisualTask(Mock(), Task("Google Chrome","chatgpt","Hello"))
        step.require_chrome = Mock()
        step.address = Mock(side_effect=[
            {"focused":True, "value":""}, {"focused":True,"value":""}, {"focused":True,"value":""},
            {"focused":True,"value":"https://chatgpt.com/"}, {"value":"chatgpt.com"}])
        step.inspect = Mock(return_value={"1":{"blank": True,"selected":True}})
        step.page = Mock(return_value=dict(name="Editor",aid="",empty=False,matches=False))
        step.send = Mock(side_effect=lambda command, target, guard, *args: guard())
        with self.assertRaisesRegex(DesktopError,"giữ nguyên"):
            step.website()
        self.assertFalse(any("Hello" in c.args[0] for c in step.send.call_args_list))
