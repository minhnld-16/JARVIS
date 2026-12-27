"""Tests of the real command parser, safety gate, input planner and Live boundary."""
import asyncio
import sys
import unittest
from unittest.mock import Mock, patch

from core import desktop, local_turn, phonegate
from vendor.freefall.src.freefall.types import DisplayGeometry, Frame


original_ask = desktop.Operation.ask


class DesktopTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.live = object()
        self.controller = desktop.Desktop(Mock())
        self.addCleanup(self.controller.stop)
        prefix = "vendor.freefall.src.freefall."
        def mocked(name, **kwargs):
            return self.enterContext(patch(name, **kwargs))
        mocked("core.desktop_routines.match_request", return_value=None)
        self.gate = mocked("core.desktop.Operation.ask")
        self.surface = mocked("core.desktop_windows.Surface").return_value
        self.surface.hints.return_value = []
        self.surface.target.return_value = "Seven"
        self.surface.fresh.return_value = True
        self.surface.buttons.return_value = [("Seven", (50, 30))]
        self.surface.observe.return_value = Frame(
            b"jpeg", 200, 100, 1., display=DisplayGeometry(1, 0, 0, 200, 100, 1))
        mocked("core.desktop_windows.named_window", return_value="Calculator")
        self.config = mocked("memory.config_manager.load_api_keys", return_value={"desktop_speed":"fast"})
        mocked(prefix + "capture.displays.cursor_position", return_value=(0, 0))
        self.backend = mocked(prefix + "act.windows.WindowsBackend").return_value
        self.backend.max_type_chars = 1260
        self.monitor = mocked(prefix + "act.interrupt.UserInputMonitor")
        self.monitor.return_value.start.return_value.error = None

    async def start(self, task="Bấm nút 7 trong Calculator"):
        self.controller.arm(task, self.live)
        _, image = await self.controller.call({"command": "observe"}, self.live)
        self.assertIsNotNone(image)
        self.assertIn(self.controller.active.token, image[2])
        return self.controller.active.token

    async def act(self, command, token):
        return await self.controller.call(dict(command=command, frame=token), self.live)

    async def test_movement_keyboard_and_stale_replay(self):
        token = await self.start()
        _, img = await self.act("click 50 30", token)
        self.assertTrue(img)
        events = [call.args[0].kind for call in self.backend.post.call_args_list]
        self.assertGreater(events.count("mouse_move"), 1)
        self.assertEqual(events.count("mouse_down"), 1)
        self.assertEqual(events[-1], "mouse_up")
        self.assertIsNone((await self.act("click 50 30", token))[1])
        self.assertEqual(len(events), self.backend.post.call_count)
        _, img = await self.act("press 9", self.controller.active.token)
        self.assertTrue(img)
        self.assertEqual(self.backend.post.call_args.args[0].kind, "key_up")
        await self.act("finish", self.controller.active.token)
        self.assertIsNone(self.controller.active)
        self.assertFalse(any(m.endswith("freefall.brain") for m in sys.modules))

    async def test_no_implicit_authority(self):
        self.assertIsNone((await self.act("observe", ""))[1])
        self.controller.arm("Bấm nút", self.live)
        with phonegate.origin(123):
            self.assertIsNone((await self.act("observe", ""))[1])
        self.assertIsNone((await self.controller.call({"command":"observe"}, object()))[1])
        self.gate.assert_not_called()
        self.surface.observe.assert_not_called()

    async def test_vision_only_never_matches(self):
        self.controller.vision_only = True
        with patch("core.desktop_routines.match_request",side_effect=AssertionError) as matcher:
            await self.start("Mở ChatGPT trên Chrome")
            matcher.assert_not_called()
        self.assertEqual(self.controller.active.route, "vision")

    async def test_route_recovery_is_not_pure_vision(self):
        with patch("core.desktop_routines.match_request",return_value=True), patch(
                "core.desktop_routines.perform",side_effect=desktop.VisualRecovery("missing control")) as fn:
            await self.start("Mở ChatGPT trên Chrome")
            self.assertEqual(self.controller.active.route, "mixed")
            await self.act("observe","")
            fn.assert_called_once()
        self.backend.post.assert_not_called()

    async def test_denied_no_capture(self):
        self.gate.side_effect = desktop.DesktopError("từ chối")
        self.controller.arm("Bấm nút", self.live)
        self.assertIsNone((await self.act("observe", ""))[1])
        self.surface.observe.assert_not_called()
        self.assertIsNone(self.controller.active)

    async def test_auto_local_observe_and_keep_sensitive_confirmation(self):
        self.config.return_value["desktop_auto"] = True
        await self.start("Mở ứng dụng Antigravity")
        self.gate.assert_not_called()
        await self.controller.active.confirm_action(Mock(verb="click", raw="click 30 20"),
                                                    Mock(reason="payment"))
        self.gate.assert_called_once()

    async def test_unrelated_transcript_never_arms(self):
        self.config.return_value["desktop_auto"] = True
        for words in ("game màu trắng á", "tại sao dùng chuột không được", "Mô tả ứng dụng"):
            self.controller.arm(words, self.live)
            self.assertIsNone((await self.act("observe", ""))[1])
        self.surface.observe.assert_not_called()
        self.gate.assert_not_called()

    async def test_visual_draft_uses_current_control_and_stops_before_send(self):
        self.config.return_value["desktop_auto"] = True
        self.surface.hints.return_value = [("Edit", "Editor", 85, 45)]
        self.surface.target.return_value = "Editor"
        token = await self.start("Mở trang web và nhập prompt vào ô chat, không bấm Gửi")
        self.assertFalse(self.controller.active.guide)
        self.assertTrue(self.controller.active.draft)
        _, image = await self.act('type "Hello"', token)
        self.assertIn("Nothing typed", image[2])
        self.backend.post.assert_not_called()
        await self.act("click @1", self.controller.active.token)
        events = [c.args[0] for c in self.backend.post.call_args_list]
        click = next(e for e in events if e.kind == "mouse_down")
        self.assertEqual((click.x, click.y), (85.5, 45.5))
        await self.act('type "Hello"', self.controller.active.token)
        self.assertTrue(self.controller.active.draft_typed)
        self.assertEqual(self.backend.post.call_args.args[0].kind, "unicode")
        count = self.backend.post.call_count
        await self.act("press enter", self.controller.active.token)
        self.assertEqual(count, self.backend.post.call_count)
        self.gate.assert_not_called()

    async def test_moved_control_never_clicked(self):
        self.surface.hints.return_value = [("ListItem", "Antigravity", 60, 30)]
        self.surface.target.return_value = "Antigravity IDE"
        token = await self.start("Mở ứng dụng Antigravity")
        _, image = await self.act("double @1", token)
        self.assertIn("Nothing sent", image[2])
        self.backend.post.assert_not_called()

    async def test_no_draft_in_address_bar(self):
        self.surface.target.return_value = "Thanh địa chỉ và tìm kiếm"
        token = await self.start("Mở ChatGPT trên Google và tự điền promt bất kì trong khung chat")
        _, image = await self.act('type "Hello"', token)
        self.assertIn("Address bar", image[2])
        self.backend.post.assert_not_called()

    async def test_guide_never_injects(self):
        token = await self.start("Chỉ cho tôi cách bấm trên màn hình")
        _, image = await self.act("circle 50 30 8", token)
        self.assertTrue(image)
        self.assertEqual(self.controller.ui.desktop_event.call_args.args[0]["event"], "draw")
        await self.act("click 50 30", self.controller.active.token)
        self.assertIsNone(self.controller.active)
        self.backend.post.assert_not_called()

    async def test_focus_change_and_reobserve(self):
        token = await self.start()
        self.surface.fresh.return_value = False
        _, img = await self.act("press 9", token)
        self.assertIn("Nothing sent", img[2])
        self.backend.post.assert_not_called()
        self.assertTrue((await self.act("observe", ""))[1])
        self.assertNotEqual(token, self.controller.active.token)

    async def test_takeover(self):
        token = await self.start()
        self.monitor.call_args.kwargs["on_user_input"]("mouse_move", None, 0)
        self.assertIsNone((await self.act("click 50 30", token))[1])
        self.backend.post.assert_not_called()

    async def test_background_exact_unique_button(self):
        token = await self.start("Trong nền, bấm 7 trong Calculator")
        _, img = await self.act('button "Seven"', token)
        self.assertTrue(img)
        self.assertIn("No visible change", img[2])
        self.surface.invoke.assert_called_once()
        self.surface.target.return_value = "Eight"
        await self.act("button Seven", self.controller.active.token)
        self.surface.invoke.assert_called_once()
        self.backend.post.assert_not_called()

    async def test_id_variant_and_permission_choice(self):
        self.surface.hints.return_value = [("Button", "Chặn", 50, 30)]
        self.surface.target.return_value = "Chặn"
        token = await self.start()
        _, image = await self.act("click @ID 1", token)
        self.assertIn("Permission choice withheld", image[2])
        self.backend.post.assert_not_called()

    async def test_outside_frame_returns_new_observation(self):
        token = await self.start()
        _, image = await self.act("click 750 885", token)
        self.assertIn("Nothing sent", image[2])
        self.assertNotEqual(token, self.controller.active.token)
        self.backend.post.assert_not_called()

    async def test_finish_after_rejected_input_refreshes_without_replay(self):
        token = await self.start()
        self.surface.fresh.return_value = False
        await self.act("click 50 30", token)
        _, image = await self.act("finish", self.controller.active.token)
        self.assertIn("Finish refused", image[2])
        self.backend.post.assert_not_called()
        self.surface.fresh.return_value = True
        await self.act("click 50 30", self.controller.active.token)
        await self.act("finish", self.controller.active.token)
        self.assertIsNone(self.controller.active)

    async def test_changed_target_is_not_offered_again(self):
        self.surface.hints.return_value = [("Button", "Seven", 50, 30), ("Button", "Eight", 80, 30)]
        token = await self.start()
        self.surface.target.return_value = "Other"
        _, image = await self.act("click @1", token)
        self.assertIn("Target mismatch", image[2])
        self.assertNotIn(1, self.controller.active.controls)
        self.assertIn(2, self.controller.active.controls)
        self.backend.post.assert_not_called()

    async def test_navigation_does_not_submit_chat(self):
        token = await self.start("Điều khiển máy tính, mở lại hội thoại thử")
        for target, command in [("Nhập câu lệnh", 'type "test"'),
                                ("Nhập câu lệnh", "press enter"), ("Gửi tin nhắn", "click 50 30")]:
            self.surface.target.return_value = target
            _, image = await self.act(command, token)
            self.assertIn("Nothing sent", image[2])
            token = self.controller.active.token
        self.backend.post.assert_not_called()

    async def test_wait_suppresses_repeated_scroll(self):
        self.surface.hints.return_value = [("Button", "Ngừng tạo câu trả lời", 50, 30)]
        token = await self.start("Điều khiển máy tính, chờ trả lời xong")
        await self.act("scroll 50 30 0 100", token)
        count = self.backend.post.call_count
        self.assertGreater(count, 0)
        _, image = await self.act("scroll 50 30 0 100", self.controller.active.token)
        self.assertIn("Use observe", image[2])
        self.assertEqual(count, self.backend.post.call_count)

    async def test_wait_reobserves_without_resubmitting(self):
        self.surface.hints.return_value = [("Button", "Ngừng", 50, 30)]
        token = await self.start("Điều khiển máy tính, chờ trả lời xong")
        self.surface.hints.return_value = []
        _, image = await self.act("finish", token)
        self.assertIn("still showed", image[2])
        self.assertNotEqual(token, self.controller.active.token)
        await self.act("finish", self.controller.active.token)
        self.assertIsNone(self.controller.active)
        self.backend.post.assert_not_called()

    async def test_single_number_requires_current_control(self):
        self.surface.hints.return_value = [("Button", "Seven", 50, 30)]
        token = await self.start()
        await self.act("click 2", token)
        self.backend.post.assert_not_called()
        await self.act("click 1", token)
        self.backend.post.assert_called()

    async def test_background_does_not_fall_back(self):
        token = await self.start("Trong nền, bấm 7 trong Calculator")
        await self.act("press 7", token)
        self.assertIsNone(self.controller.active)
        self.surface.invoke.assert_not_called()
        self.backend.post.assert_not_called()

    async def test_multiline_rejected(self):
        token = await self.start()
        await self.act("click 12 12\\npress enter", token)
        self.backend.post.assert_not_called()
        self.assertIsNone(self.controller.active)

    async def test_stop_unblocks_pending_consent(self):
        self.controller.arm("Bấm nút", self.live)
        with patch("core.confirm.request") as request:
            request.side_effect = lambda *a, **kwargs: self.controller.stop()
            self.gate.side_effect = lambda detail: original_ask(self.controller.active, detail)
            self.assertIsNone((await asyncio.wait_for(self.act("observe", ""), 2))[1])
            request.assert_called_once()
            self.surface.observe.assert_not_called()

    def test_retired_bridge(self):
        from core.mcp_host import MCPHost
        host = MCPHost()
        spec = {"env":{"JARVIS_FF_MCP":"1"}, "enabled":True}
        with patch.object(host, "load_registry", return_value={"freefall":spec}):
            self.assertEqual(host.list_servers(), [])
            with self.assertRaises(ValueError):
                host.connect("freefall")

    def test_local_input(self):
        turn = local_turn.VoiceTurn()
        turn.update("Bấm nút phát trong Spotify", True)
        self.assertTrue(local_turn.desktop_request(turn.claim()))
        self.assertEqual(turn.claim(), "")
        self.assertTrue(local_turn.is_stop("Jarvis, dừng điều khiển"))
        self.assertFalse(local_turn.is_stop("dùng chuột"))
        self.assertTrue(local_turn.desktop_request("Trong nền, bấm số 7 trong Calculator"))
        self.assertFalse(local_turn.desktop_request("Mở bài hát này"))
        self.assertTrue(local_turn.desktop_request("Jarvis ơi, mở ứng dụng Antigravity"))
        self.assertTrue(local_turn.desktop_request("Mở ChatGPT trên Google rồi nhập một prompt"))
        self.assertTrue(local_turn.desktop_request("Ẩn thanh bên của ứng dụng"))
        self.assertTrue(local_turn.desktop_request("Hiển thị thanh công cụ"))
        self.assertFalse(local_turn.desktop_request("Cách ẩn thanh bên thế nào?"))
        self.assertFalse(local_turn.desktop_request("Ăn gì trong menu?"))
        self.assertTrue(local_turn.desktop_request("Tạo lại câu trả lời"))
        self.assertTrue(local_turn.desktop_request("Đổi model sang phiên bản khác"))
        self.assertTrue(local_turn.desktop_request("Dừng tạo câu trả lời"))
        self.assertTrue(local_turn.desktop_request("Nhấn Shift+Enter để xuống dòng"))
        self.assertTrue(local_turn.desktop_request("Tạm dừng video YouTube"))
        self.assertTrue(local_turn.desktop_request("Tắt tiếng trình phát"))
        self.assertTrue(local_turn.desktop_request("Mở tab Hình ảnh"))
        self.assertTrue(local_turn.desktop_request("Tìm repo trên GitHub"))
        self.assertTrue(local_turn.desktop_request("Sao chép link clone"))
        self.assertFalse(local_turn.desktop_request("Tại sao nút này bị ẩn?"))

    async def test_press_normalization_and_recoverable_invalid_command(self):
        self.config.return_value["desktop_auto"] = True
        self.surface.target.return_value = "Hỏi ChatGPT"
        token = await self.start("Nhấn Shift+Enter để xuống dòng trong ChatGPT")
        _, img = await self.act('press "Shift + Enter"', token)
        self.assertIn("Input sent", img[2])
        _, img = await self.act("press nonexistent_key_xyz", self.controller.active.token)
        self.assertIn("Invalid command", img[2])
        self.assertIsNotNone(self.controller.active)
        _, img = await self.act("press enter", self.controller.active.token)
        self.assertIn("Nothing sent", img[2])

    async def test_type_allowed_when_editing_prompt_without_submit(self):
        self.config.return_value["desktop_auto"] = True
        self.surface.hints.return_value = [("Edit", "Hỏi ChatGPT", 85, 45)]
        self.surface.target.return_value = "Hỏi ChatGPT"
        token = await self.start("Sửa prompt đã gửi trong ô chat thành xin chào")
        _, img = await self.act("click @1", token)
        self.assertIn("Input sent", img[2])
        _, img = await self.act('type "xin chào"', self.controller.active.token)
        self.assertIn("Input sent", img[2])
        _, img = await self.act("press enter", self.controller.active.token)
        self.assertIn("Nothing sent", img[2])

    async def test_three_digit_control_id_supported(self):
        self.config.return_value["desktop_auto"] = True
        self.surface.hints.return_value = [("Button", f"Btn {i}", 10 + i, 20) for i in range(1, 106)]
        self.surface.target.return_value = "Btn 105"
        token = await self.start("Bấm nút số 105")
        _, img = await self.act("click @105", token)
        self.assertIn("Input sent", img[2])

    def test_jsonl_tracer_redacts_typed_text(self):
        import json, tempfile
        from pathlib import Path
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "trace.jsonl"
            tracer = desktop.make_jsonl_tracer(p)
            run = SimpleNamespace(route="vision", task="test task", token="12345", controls={1: ("Edit", "Box", 1, 2)})
            tracer(run, "11111", 'type "my secret password"', ("ok", (b"j", "image/jpeg", "Input sent. Frame 12345", "desktop")))
            line = json.loads(p.read_text(encoding="utf-8").strip())
            self.assertNotIn("secret", line["command"])
            self.assertIn("type <", line["command"])
            self.assertEqual(line["controls_count"], 1)

    async def test_negative_click_constraint_is_not_guide_mode(self):
        self.config.return_value["desktop_auto"] = True
        self.surface.hints.return_value = [("Button", "Cho phép lần này", 50, 30)]
        self.surface.target.return_value = "Cho phép lần này"
        token = await self.start("Đóng hộp thoại xin quyền bằng Escape. Không bấm Cho phép.")
        self.assertFalse(self.controller.active.guide)
        _, img = await self.act("click @1", token)
        self.assertIn("Permission choice withheld", img[2])
        _, img = await self.act("press escape", self.controller.active.token)
        self.assertIn("Input sent", img[2])

    async def test_spotify_popup_constraint_is_not_guide_mode(self):
        self.config.return_value["desktop_auto"] = True
        token = await self.start("Tắt popup quảng cáo Spotify bằng nút X. Không bấm vào nội dung quảng cáo hay nút mua Premium.")
        self.assertFalse(self.controller.active.guide)

    def test_location_prefixed_vietnamese_requests(self):
        self.assertTrue(local_turn.desktop_request("Trong ô chat ChatGPT, gõ LineA2, nhấn Shift+Enter xuống dòng, rồi gõ LineB2. Không bấm Gửi."))
        self.assertTrue(local_turn.desktop_request("Trên YouTube, tắt tiếng video."))
        self.assertTrue(local_turn.desktop_request("Ở GitHub, sao chép link clone."))
        self.assertFalse(local_turn.desktop_request("Trên máy tính của tôi, tại sao chuột không chạy?"))

    async def test_foreground_repeated_no_change_action_is_blocked(self):
        self.config.return_value["desktop_auto"] = True
        token = await self.start("Đóng hộp thoại bằng Escape")
        _, img = await self.act("press escape", token)
        self.assertIn("no visible change", img[2])
        _, img = await self.act("press escape", self.controller.active.token)
        self.assertIn("no visible change", img[2])
        count = self.backend.post.call_count
        _, img = await self.act("press escape", self.controller.active.token)
        self.assertIn("Repeated action", img[2])
        self.assertEqual(count, self.backend.post.call_count)

    async def test_premature_finish_before_any_action_reobserves_once(self):
        self.config.return_value["desktop_auto"] = True
        token = await self.start("Trên Google, bấm tab Tin tức.")
        _, img = await self.act("finish", token)
        self.assertIn("no action has been executed yet", img[2])
        self.assertIsNotNone(self.controller.active)
        await self.act('finish "done"', self.controller.active.token)
        self.assertIsNone(self.controller.active)

    async def test_multistep_plan_echo_and_premature_finish(self):
        self.config.return_value["desktop_auto"] = True
        self.surface.hints.return_value = [("Button", "Seven", 50, 30)]
        self.surface.target.return_value = "Seven"
        token = await self.start("Mở Calculator, bấm 7, rồi bấm 8.")
        self.assertTrue(self.controller.active.multi_step)
        self.assertEqual(self.controller.active.max_steps, 80)
        # First mutating action before plan is nudged once
        _, img = await self.act("click @1", token)
        self.assertIn("Plan required first", img[2])
        self.backend.post.assert_not_called()
        # Recording plan logs to UI and echoes Plan on next frames
        _, img = await self.act('plan "1. Mở Calculator | 2. Bấm 7 | 3. Bấm 8"', self.controller.active.token)
        self.assertIn("Plan recorded", img[2])
        self.assertIn("Plan: 1. Mở Calculator | 2. Bấm 7 | 3. Bấm 8", img[2])
        self.assertTrue(any("Kế hoạch:" in str(c.args[0]) for c in self.controller.ui.write_log.call_args_list))
        # Execute 1 action -> premature finish refused once for multi_step
        _, img = await self.act("click @1", self.controller.active.token)
        self.assertIn("Done (1):", img[2])
        self.assertIn("Goal: Mở Calculator, bấm 7, rồi bấm 8.", img[2])
        _, img = await self.act("finish", self.controller.active.token)
        self.assertIn("only 1 action(s)", img[2])
        self.assertIsNotNone(self.controller.active)
        # Execute 2nd action -> finish allowed
        await self.act("press 8", self.controller.active.token)
        await self.act("finish", self.controller.active.token)
        self.assertIsNone(self.controller.active)

    async def test_cross_turn_anaphora_injects_previous_context(self):
        self.config.return_value["desktop_auto"] = True
        token = await self.start("Bấm nút 7 trong Calculator")
        await self.act("click 50 30", token)
        await self.act("finish", self.controller.active.token)
        self.assertIsNotNone(self.controller.last_run_summary)
        self.controller.arm("Sao chép xong câu trả lời đó thì mở Notepad, dán vào và lưu thành file test_jarvis.txt.", self.live)
        _, img = await self.controller.call({"command": "observe"}, self.live)
        self.assertIn("Previous task context:", img[2])
        self.assertIn("Bấm nút 7 trong Calculator", img[2])

    async def test_ai_translate_enables_send_requested(self):
        self.config.return_value["desktop_auto"] = True
        self.surface.target.return_value = "Hỏi Gemini"
        token = await self.start('Tìm "Python" trên Wikipedia, đổi sang tiếng Anh, chép đoạn đầu, sang Gemini nhờ dịch ra tiếng Việt.')
        self.assertTrue(self.controller.active.send_requested)
        await self.act('plan "1. Wiki | 2. EN | 3. Copy | 4. Gemini"', token)
        _, img = await self.act("press enter", self.controller.active.token)
        self.assertIn("Input sent", img[2])

    async def test_four_digit_at_id_gives_recoverable_pixel_hint(self):
        self.config.return_value["desktop_auto"] = True
        token = await self.start("Bấm nút phát trên Spotify")
        _, img = await self.act("click @1096", token)
        self.assertIn("omit '@'", img[2])
        self.assertIsNotNone(self.controller.active)
        self.backend.post.assert_not_called()

    async def test_key_value_command_normalization_and_none_parse_feedback(self):
        self.config.return_value["desktop_auto"] = True
        token = await self.start("Nhập tên file test_jarvis.txt vào hộp thoại và bấm lưu")
        _, img = await self.act("click x=50 y=30", token)
        self.assertIn("Input sent", img[2])
        _, img = await self.act('type text="test_jarvis.txt"', self.controller.active.token)
        self.assertIn("Input sent", img[2])
        typed = "".join(c.args[0].text for c in self.backend.post.call_args_list if c.args[0].kind == "unicode")
        self.assertEqual(typed, "test_jarvis.txt")
        _, img = await self.act("click foo bar", self.controller.active.token)
        self.assertIn("Invalid command", img[2])
        _, img = await self.act("double click 50, 30", self.controller.active.token)
        self.assertIn("Input sent", img[2])
        self.assertEqual(desktop._normalize_command('type "ha noi" into @33'), 'type "ha noi"')
        self.assertEqual(desktop._normalize_command('hotkey "win+downarrow"'), "press win+down")

    async def test_plan_trailing_chained_action_is_rejected_loudly(self):
        self.config.return_value["desktop_auto"] = True
        token = await self.start("Mở Notepad, dán vào rồi lưu thành file test.txt")
        _, img = await self.act('plan "1) Mở Notepad 2) Dán 3) Lưu" | press win', token)
        self.assertIn("NOT executed", img[2])
        self.assertEqual(self.controller.active.plan, "1) Mở Notepad 2) Dán 3) Lưu")
        self.backend.post.assert_not_called()

    async def test_empty_clipboard_copy_and_paste_feedback(self):
        self.config.return_value["desktop_auto"] = True
        with patch("core.desktop._clipboard_char_count", return_value=0):
            token = await self.start("Chép đoạn đầu rồi dán vào Notepad")
            await self.act('plan "1) Copy 2) Paste"', token)
            _, img = await self.act("press ctrl+c", self.controller.active.token)
            self.assertIn("STILL EMPTY (0 chars)", img[2])
            _, img = await self.act("press ctrl+v", self.controller.active.token)
            self.assertIn("pasted NOTHING", img[2])

    async def test_wait_command_is_safe_and_non_mutating(self):
        self.config.return_value["desktop_auto"] = True
        token = await self.start("Mở Spotify, tìm một bài rồi phát")
        await self.act('plan "1) Mở Spotify 2) Phát"', token)
        _, img = await self.act("wait 500", self.controller.active.token)
        self.assertIn("Waited 0.5s", img[2])
        self.assertIsNotNone(self.controller.active)
        self.backend.post.assert_not_called()

    async def test_chained_type_command_is_blocked_cleanly(self):
        self.config.return_value["desktop_auto"] = True
        token = await self.start("Mở Notepad, gõ test rồi lưu")
        await self.act('plan "1) Mở Notepad 2) Lưu"', token)
        _, img = await self.act('type "Notepad", press enter', self.controller.active.token)
        self.assertIn("do NOT chain another action", img[2])
        self.backend.post.assert_not_called()

    def test_local_turn_multistep_shorthand_typos_unaccented(self):
        for prompt in (
            'Mở ChatGPT trong Cốc Cốc, chat mới, hỏi "Gợi ý 3 món ăn tối", bấm gửi, chờ trả lời xong rồi sao chép câu trả lời.',
            'Sao chép xong câu trả lời đó thì mở Notepad, dán vào và lưu thành file test_jarvis.txt.',
            'Mở YouTube trong Cốc Cốc, tìm "nhạc lofi", mở video đầu tiên, chỉnh tốc độ 1.25, bật phụ đề nếu có rồi toàn màn hình.',
            'Tìm "Python" trên Wikipedia, đổi sang tiếng Anh, chép đoạn đầu, sang Gemini nhờ dịch ra tiếng Việt.',
            'Mở Spotify, tìm một bài, phát, chỉnh âm lượng nhỏ lại, thu nhỏ Spotify rồi mở Calculator tính 125 x 8.',
            'Mở ChatGPT, gửi một câu hỏi dài, đang trả lời thì dừng lại, sửa câu hỏi rồi gửi lại.',
            'mo coc coc vao yt tim nhac chill roi tat tieng',
            'vao cc mo gg tim thoi tiet ha noi roi bam tab hinh anh',
            'bat caculator tinh 45 x 12 xong thu nho no',
            'mo notepd go xin chao jarvis roi luu thanh file test_note.txt',
            'qua chatgbt hoi 2+2 bang may roi chep cai do dan vao np',
            'len wikipeda tim Ha Noi sau do doi ngon ngu sang tieng Anh',
        ):
            self.assertTrue(local_turn.desktop_request(prompt), f"Should arm: {prompt}")
