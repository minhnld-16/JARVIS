import json
import os
import tempfile
import subprocess
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from plugins import spotify_control as sp
from plugins import _telegram_ops as ops
from plugins import _spotify_desktop as desktop

PLAYLIST = {"name": "iu đời iu cả emm <3"}


class Element:
    def __init__(self, text="", kind="Group", role="", url="", children=(), invoke=None):
        self.element_info = SimpleNamespace(name=text, control_type=kind, element=SimpleNamespace(
            GetCurrentPropertyValue=lambda key: role, CurrentHasKeyboardFocus=True))
        self.children = list(children)
        self.iface_value = SimpleNamespace(CurrentValue=url, SetValue=self.set_value)
        self.iface_invoke = SimpleNamespace(Invoke=Mock(side_effect=invoke))
        self.set_focus = Mock()
        self.type_keys = Mock()

    def set_value(self, text):
        self.iface_value.CurrentValue = text

    def descendants(self, control_type=None):
        result = []
        for child in self.children:
            if control_type is None or child.element_info.control_type == control_type:
                result.append(child)
            result.extend(child.descendants(control_type))
        return result

    def is_enabled(self):
        return True


def song_row(title="Bài hát", artist="Ca sĩ", number=None, invoke=None):
    label = "Phát " + title + (" của " + artist if number else "")
    play = Element(label, "Button", invoke=invoke)
    children = [play, Element(title, "Hyperlink", url="https://xpui.app.spotify.com/track/t"),
                Element(artist, "Hyperlink", url="https://xpui.app.spotify.com/artist/a")]
    return Element((str(number) + " " if number else "") + title, "DataItem", "row", children=children), play


def fixture(playing=False):
    song = Element("Bài hát", "Hyperlink", url="https://xpui.app.spotify.com/album/a")
    artist = Element("Ca sĩ", "Hyperlink", url="https://xpui.app.spotify.com/artist/a")
    now = Element("Đang phát: Bài hát của Ca sĩ", children=[song, artist])
    toggle = Element("Tạm dừng" if playing else "Phát", "Button")
    toggle.iface_invoke.Invoke.side_effect = lambda: setattr(toggle.element_info, "name",
        "Phát" if toggle.element_info.name == "Tạm dừng" else "Tạm dừng")
    shuffle = Element("Bật tính năng Trộn bài thông minh cho khác", "Button")
    bar = Element("Thanh Đang phát", children=[now, toggle, shuffle])
    main = Element("Tìm kiếm Bài hát Ca sĩ | Spotify", role="main")
    root = Element(children=[bar, main])
    return desktop.DesktopSpotify(root), main, toggle, shuffle, song


class SpotifyTests(unittest.TestCase):
    def test_open_song_is_play_and_legacy_route_keeps_artist(self):
        params = sp.parse_command('mở bài "Miên Man" của ca sĩ "Minh Huy" trên Spotify')
        self.assertEqual((params["action"], params["song"], params["artist"]), ("play", "Miên Man", "Minh Huy"))
        from actions import spotify_controller as legacy
        with patch.object(legacy.sys, "platform", "win32"), patch.object(sp, "run", return_value="ok") as run:
            legacy.spotify_controller({"action": "search_play", "query": "Miên Man", "artist": "Minh Huy"})
        self.assertEqual(run.call_args.args[0]["action"], "play")
        self.assertEqual(run.call_args.args[0]["artist"], "Minh Huy")

    def test_popup_after_search_closes_before_generic_play_and_waits_for_progress(self):
        api, main, toggle, _, _ = fixture()
        row, play = song_row()
        play.element_info.name = "Phát"
        close = Element("Đóng", "Button")
        buy = Element("Mua Premium", "Button")
        popup = Element("Ưu đãi Premium", role="dialog", children=[buy, close])
        api.driver = Mock()
        api.search = Mock()
        def find(*args):
            api.root.children.append(popup)
            return [(row, ["Ca sĩ"])]
        api.scroll_rows = find
        clicked = []
        def click(button):
            clicked.append(button)
            if button == close:
                api.root.children.remove(popup)
            if button == play:
                toggle.element_info.name = "Tạm dừng"
        api.driver.click.side_effect = click
        original = api.state
        steps = iter([0, 0, 0, 5000])
        api.state = Mock(side_effect=lambda: dict(original(), progress=next(steps)))
        with patch.object(desktop.time, "sleep"):
            self.assertIn("Đang phát", api.song("Bài hát", "Ca sĩ"))
        self.assertEqual(clicked, [close, play])
        self.assertEqual(api.state.call_count, 4)

    def test_unrelated_close_and_purchase_are_untouched(self):
        api, main, _, _, _ = fixture()
        close = Element("Close", "Button")
        main.children = [Element("Settings", role="dialog", children=[close]),
                         Element("Premium", role="alertdialog", children=[Element("Subscribe", "Button")])]
        api.driver = Mock()
        self.assertFalse(api.dismiss_popup())
        api.driver.click.assert_not_called()

    def test_stuck_popup_does_not_click_through(self):
        api, main, _, _, _ = fixture()
        later = Element("Not now", "Button")
        main.children = [Element("Premium", role="dialog", children=[later])]
        api.driver = Mock()
        with patch.object(desktop.time, "sleep"), self.assertRaises(desktop.DesktopError):
            api.invoke(Element("Play", "Button"))
        api.driver.click.assert_called_once_with(later)

    def test_recycled_playlist_row_reloads_without_click(self):
        api, _, _, _, _ = fixture()
        api.driver = Mock()
        with patch.object(desktop, "COMError", RuntimeError), patch.object(desktop.time, "sleep"):
            api._scan = Mock(side_effect=[RuntimeError("stale"), ["row"]])
            self.assertEqual(api.scroll_rows("Song", "Artist", "List"), ["row"])
        api.driver.click.assert_not_called()

    def test_all_requested_vietnamese_commands(self):
        cases = [
            ('Jarvis, phát bài "Bài hát" của "Ca sĩ" trên Spotify.', {"action": "play", "song": "Bài hát", "artist": "Ca sĩ"}),
            ('Jarvis, tìm bài "Bài hát" trên Spotify.', {"action": "search", "song": "Bài hát"}),
            ('Jarvis, phát playlist iu đời iu cả emm <3.', {"action": "playlist", "playlist": PLAYLIST["name"]}),
            ('Jarvis, phát playlist "Nhạc khác".', {"action": "playlist", "playlist": "Nhạc khác"}),
            ('Jarvis, phát bài "Bài hát" trong playlist "Nhạc khác".', {"action": "play", "song": "Bài hát", "playlist": "Nhạc khác"}),
            ('Jarvis, chuyển bài.', {"action": "next"}), ('Jarvis, bài trước.', {"action": "previous"}),
            ('Jarvis, tạm dừng nhạc.', {"action": "pause"}), ('Jarvis, tiếp tục nhạc.', {"action": "resume"}),
            ('Jarvis, đang phát bài gì?', {"action": "current"})]
        for phrase, expected in cases:
            with self.subTest(phrase=phrase):
                parsed = sp.parse_command(phrase)
                for key, value in expected.items():
                    self.assertEqual(parsed[key], value)

    def test_telegram_uses_same_plugin_and_guard(self):
        self.assertTrue(any(o.get("cmd") == "spotify" for o in ops.EXTRA_OPS))
        with patch.object(sp, "execute_sync", return_value="ok") as run:
            self.assertEqual(ops.produce("spotify", 'phát bài "Bài hát"')["text"], "ok")
            self.assertEqual(run.call_args.args[0]["song"], "Bài hát")

    def test_slow_request_returns_then_publishes_without_starting_duplicate(self):
        gate = threading.Event()
        published = threading.Event()
        player = SimpleNamespace(show_content=Mock(side_effect=lambda *args: published.set()),
                                 write_log=Mock(), request_say=Mock())
        def slow(parameters):
            gate.wait(5)
            return "late result"
        with patch.object(sp, "_execute_unlocked", side_effect=slow) as execute:
            try:
                started = time.monotonic()
                self.assertIn("đang xử lý", sp.run({"action": "current"}, player))
                self.assertLess(time.monotonic() - started, 2.8)
                self.assertIn("đang xử lý", sp.run({"action": "next"}, player))
                execute.assert_called_once()
            finally:
                gate.set()
            self.assertTrue(published.wait(1))
        self.assertEqual(sp.run({"action": "status"}), "late result")


    def test_current_reads_desktop_without_credentials(self):
        api, main, toggle, _, _ = fixture()
        self.assertIn("Đang tạm dừng: Bài hát — Ca sĩ", api.current())
        toggle.element_info.name = "Tạm dừng"
        self.assertIn("Đang phát: Bài hát", api.current())
        self.assertNotIn("PLUGIN_SETTINGS", vars(sp))
        self.assertIn("không cần Client ID", sp.run({"action": "authorize"}))

    def test_pause_resume_are_verified_and_idempotent(self):
        api, _, toggle, _, _ = fixture()
        self.assertIn("tạm dừng rồi", api.control("pause"))
        toggle.iface_invoke.Invoke.assert_not_called()
        self.assertIn("tiếp tục", api.control("resume"))
        self.assertEqual(toggle.element_info.name, "Tạm dừng")
        self.assertIn("tạm dừng Spotify", api.control("pause"))
        self.assertEqual(toggle.iface_invoke.Invoke.call_count, 2)

    def test_next_changes_track_once(self):
        api, _, _, _, _ = fixture(playing=True)
        button = Element("Tiếp", "Button")
        api.scope("bar").children.append(button)
        api.state = Mock(side_effect=[
            {"song": "before", "artists": [], "playing": True, "progress": 30000},
            {"song": "after", "artists": [], "playing": True, "progress": 0}])
        self.assertIn("after", api.control("next"))
        button.iface_invoke.Invoke.assert_called_once()

    def test_previous_only_presses_again_after_verified_rewind(self):
        api, _, _, _, _ = fixture(playing=True)
        button = Element("Trước", "Button")
        api.scope("bar").children.append(button)
        api.state = Mock(side_effect=[
            {"song": "current", "artists": [], "playing": True, "progress": 30000},
            {"song": "current", "artists": [], "playing": True, "progress": 0},
            {"song": "previous", "artists": [], "playing": True, "progress": 0}])
        self.assertIn("previous", api.control("previous"))
        self.assertEqual(button.iface_invoke.Invoke.call_count, 2)

    def test_search_does_not_start_playback(self):
        api, main, toggle, _, _ = fixture()
        row, play = song_row()
        main.children = [row]
        api.search = Mock()
        self.assertIn("chưa phát", api.song("Bài hát", "Ca sĩ", search_only=True))
        api.search.assert_called_once_with("Bài hát Ca sĩ")
        play.iface_invoke.Invoke.assert_not_called()
        toggle.iface_invoke.Invoke.assert_not_called()

    def test_track_artist_must_match_same_row(self):
        wrong, _ = song_row(artist="Khác")
        correct, _ = song_row()
        scope = Element(children=[wrong, correct])
        self.assertEqual(desktop.track_rows(scope, "Bài hát", "Ca sĩ")[0][0], correct)
        self.assertEqual(len(desktop.track_rows(scope, "Bài hát", "Ca sĩ")), 1)

    def test_song_inside_playlist_excludes_recommendations(self):
        actual, _ = song_row(number=1)
        recommended, _ = song_row()
        scope = Element(children=[recommended, actual])
        self.assertEqual(desktop.track_rows(scope, "Bài hát", playlist_only=True)[0][0], actual)
        self.assertEqual(len(desktop.track_rows(scope, "Bài hát", playlist_only=True)), 1)

    def test_play_song_in_playlist_verifies_context(self):
        api, main, toggle, shuffle, _ = fixture()
        main.element_info.name = PLAYLIST["name"] + " - playlist by owner | Spotify"
        def play_song():
            toggle.element_info.name = "Tạm dừng"
            shuffle.element_info.name = "Bật tính năng Trộn bài thông minh cho " + PLAYLIST["name"]
        row, play = song_row(number=1, invoke=play_song)
        main.children = [row]
        api.open_playlist = Mock(return_value=PLAYLIST["name"])
        api.filter_playlist = Mock()
        result = api.song("Bài hát", "Ca sĩ", PLAYLIST["name"])
        self.assertIn("trong playlist", result)
        api.open_playlist.assert_called_once_with(PLAYLIST["name"])
        api.filter_playlist.assert_not_called()
        play.iface_invoke.Invoke.assert_called_once()

    def test_scrolls_playlist_to_song_without_using_search_filter(self):
        api, main, toggle, shuffle, _ = fixture()
        wanted = PLAYLIST["name"]
        first, first_play = song_row(title="Bài khác", number=1)

        def play_target():
            toggle.element_info.name = "Tạm dừng"
            shuffle.element_info.name = "Bật tính năng Trộn bài thông minh cho " + wanted

        target, target_play = song_row(number=40, invoke=play_target)
        main.children = [first]
        main.element_info.name = wanted + " - playlist by owner | Spotify"
        scroll = SimpleNamespace(CurrentVerticallyScrollable=True, CurrentVerticalScrollPercent=0)

        def advance(*args):
            main.children = [target]
            scroll.CurrentVerticalScrollPercent = 100

        scroll.SetScrollPercent = Mock()
        scroll.Scroll = Mock(side_effect=advance)
        main.iface_scroll = scroll
        api.open_playlist = Mock(return_value=wanted)
        api.filter_playlist = Mock()
        # Avoid the real wait when resetting a viewport that is already at top.
        with patch.object(desktop.time, "sleep"):
            result = api.song("Bài hát", "Ca sĩ", wanted)
        self.assertIn("trong playlist", result)
        scroll.Scroll.assert_called_once_with(2, 3)
        target_play.iface_invoke.Invoke.assert_called_once()
        first_play.iface_invoke.Invoke.assert_not_called()
        api.filter_playlist.assert_not_called()

    def test_mouse_wheel_fallback_finds_gia_nhu_past_unchanged_virtual_rows(self):
        api, main, _, _, _ = fixture()
        first, _ = song_row(title="Miên Man", number=1)
        target, _ = song_row(title="Giá Như", artist="CoolKid", number=58)
        main.children = [first]
        moves = []

        def wheel(amount):
            moves.append(amount)
            if moves.count(-7) == 2:
                main.children = [target]

        api.wheel_playlist = Mock(side_effect=wheel)
        api.check = Mock()
        clock = iter(i * .4 for i in range(1000))
        with patch.object(desktop.time, "sleep"), \
             patch.object(desktop.time, "monotonic", side_effect=lambda: next(clock)):
            rows = api.playlist_song_rows("Giá Như", "CoolKid")
        self.assertEqual(rows[0][0], target)
        self.assertEqual(moves, [200, -7, -7])

    def test_mouse_wheel_is_restricted_to_spotify_window(self):
        api, main, _, _, _ = fixture()
        api.root.handle = 42
        main.rectangle = lambda: SimpleNamespace(left=10, right=90, top=10, bottom=90)
        mouse = SimpleNamespace(scroll=Mock())
        gui = SimpleNamespace(GetForegroundWindow=Mock(return_value=42),
                              WindowFromPoint=Mock(return_value=7),
                              GetAncestor=Mock(return_value=42))
        with patch.dict("sys.modules", {"win32gui": gui, "pywinauto": SimpleNamespace(mouse=mouse)}):
            api.wheel_playlist(-7)
            mouse.scroll.assert_called_once_with(coords=(50, 50), wheel_dist=-7)
            mouse.scroll.reset_mock()
            gui.GetAncestor.return_value = 99
            with self.assertRaisesRegex(desktop.DesktopError, "bị cửa sổ khác che"):
                api.wheel_playlist(-7)
            mouse.scroll.assert_not_called()

    def test_coolkid_spoken_alias_and_spaces_match_only_known_artist(self):
        target, _ = song_row(title="Giá Như", artist="CoolKid", number=58)
        other, _ = song_row(title="Giá Như", artist="Other Artist", number=59)
        scope = Element(children=[target, other])
        for artist in ("CoolKid", "Cool Kid", "KunKidd"):
            self.assertEqual(desktop.track_rows(scope, "giá như", artist, playlist_only=True), [(target, ["CoolKid"])])
        self.assertFalse(desktop.track_rows(scope, "giá như", "Someone Else", playlist_only=True))

    def test_clears_stale_playlist_filter_without_enter_before_playing(self):
        api, main, _, _, _ = fixture()
        field = Element("Tìm kiếm danh sách phát", "Edit", url="Bài hát")
        row, play = song_row(number=1)
        main.children = [field, row]
        with patch.object(desktop.time, "sleep"):
            rows = api.playlist_song_rows("Bài hát")
        self.assertEqual(rows[0][0], row)
        self.assertEqual(field.iface_value.CurrentValue, "")
        field.type_keys.assert_not_called()
        play.iface_invoke.Invoke.assert_not_called()

    def test_scroll_search_does_not_play_wrong_artist_or_recommendation(self):
        api, main, _, _, _ = fixture()
        wrong, wrong_play = song_row(artist="Ca sĩ khác", number=1)
        recommendation, recommend_play = song_row()
        main.children = [wrong, recommendation]
        scroll = SimpleNamespace(CurrentVerticallyScrollable=True, CurrentVerticalScrollPercent=100,
                                 SetScrollPercent=Mock(), Scroll=Mock())
        main.iface_scroll = scroll
        with patch.object(desktop.time, "sleep"), \
             self.assertRaisesRegex(desktop.DesktopError, "chưa tìm thấy"):
            api.playlist_song_rows("Bài hát", "Ca sĩ")
        wrong_play.iface_invoke.Invoke.assert_not_called()
        recommend_play.iface_invoke.Invoke.assert_not_called()

    def test_whole_playlist_request_rebuilds_filtered_playback_context(self):
        api, main, _, _, _ = fixture(playing=True)
        title = PLAYLIST["name"]
        field = Element("Search in playlist", "Edit", url="one track")
        play = Element("Play " + title, "Button")
        main.children = [field, play]
        api.open_playlist = Mock(return_value=title)
        api.playlist_active = Mock(return_value=True)
        with patch.object(desktop.time, "sleep"):
            api.play_playlist(title)
        self.assertEqual(field.iface_value.CurrentValue, "")
        play.iface_invoke.Invoke.assert_called_once()

    def test_playlist_success_requires_requested_context(self):
        api, main, toggle, shuffle, _ = fixture(playing=True)
        title = PLAYLIST["name"]
        def change():
            shuffle.element_info.name = "Bật tính năng Trộn bài thông minh cho " + title
        play = Element("Phát " + title, "Button", invoke=change)
        main.children = [play]
        api.open_playlist = Mock(return_value=title)
        self.assertFalse(api.playlist_active(title))
        self.assertIn(title, api.play_playlist(title))
        play.iface_invoke.Invoke.assert_called_once()

    def test_ambiguous_playlists_are_not_selected(self):
        scope = Element(children=[Element("same", "Hyperlink", url="https://xpui.app.spotify.com/playlist/a"),
                                  Element("same", "Hyperlink", url="https://xpui.app.spotify.com/playlist/b")])
        with self.assertRaisesRegex(desktop.DesktopError, "nhiều playlist"):
            desktop.playlist_links(scope, "same")

    def test_playback_not_confirmed_never_reports_success(self):
        api, main, toggle, _, _ = fixture()
        row, play = song_row()
        main.children = [row]
        api.search = Mock()
        # One successful row lookup, then exceed the deadline while awaiting playback.
        api.check = Mock(side_effect=[None, None, desktop.DesktopError("Chưa xác nhận")])
        with self.assertRaisesRegex(desktop.DesktopError, "Chưa xác nhận"):
            api.song("Bài hát", "Ca sĩ")
        play.iface_invoke.Invoke.assert_called_once()

    def test_search_value_and_focus_are_checked_before_enter(self):
        api, _, _, _, _ = fixture()
        field = Element("Bạn muốn phát nội dung gì?", "ComboBox")
        api.set_text(field, "Miên Man Minh Huy")
        self.assertEqual(field.iface_value.CurrentValue, "Miên Man Minh Huy")
        field.type_keys.assert_called_once_with("{ENTER}", set_foreground=False)
        field.element_info.element.CurrentHasKeyboardFocus = False
        with self.assertRaises(desktop.DesktopError):
            api.set_text(field, "wrong focus")
        self.assertEqual(field.type_keys.call_count, 1)

    def test_helper_timeout_kills_reaps_and_does_not_replay(self):
        process = Mock(returncode=-9)
        process.poll.return_value = None
        process.communicate.return_value = ("", "")
        with patch.object(sp.subprocess, "Popen", return_value=process) as spawn, patch.object(sp, "_DESKTOP_TIMEOUT", 0):
            result = sp.execute_sync({"action": "next"})
        self.assertIn("Chưa xác nhận", result)
        spawn.assert_called_once()
        process.kill.assert_called_once()
        process.communicate.assert_called_once()

    def test_escape_kills_only_helper_and_releases_request_lock(self):
        process = Mock(returncode=-9)
        process.poll.return_value = None
        process.communicate.return_value = ("", "")
        with patch.object(sp.subprocess, "Popen", return_value=process), patch("core.tool_runtime.checkpoint", side_effect=[None, RuntimeError("stop requested")]):
            self.assertIn("stop requested", sp.execute_sync({"action": "pause"}))
        process.kill.assert_called_once()
        self.assertTrue(sp._request_lock.acquire(blocking=False))
        sp._request_lock.release()

    def test_helper_response_is_used_without_api_calls(self):
        process = Mock(returncode=0)
        process.poll.return_value = 0
        process.communicate.return_value = (json.dumps({"message": "Đang phát: Bài hát"}), "")
        with patch.object(sp.subprocess, "Popen", return_value=process) as spawn:
            self.assertEqual(sp.execute_sync({"action": "current"}), "Đang phát: Bài hát")
        self.assertTrue(spawn.call_args.args[0][-1].endswith("_spotify_desktop.py"))
        process.kill.assert_not_called()

    def test_real_hung_child_is_terminated_and_reaped(self):
        real_popen = subprocess.Popen
        processes = []
        def spawn(*args, **kwargs):
            process = real_popen([sp.sys.executable, "-I", "-c", "import sys,time; sys.stdin.read(); time.sleep(10)"], **kwargs)
            processes.append(process)
            return process
        started = time.monotonic()
        with patch.object(sp.subprocess, "Popen", side_effect=spawn), patch.object(sp, "_DESKTOP_TIMEOUT", .03):
            self.assertIn("Chưa xác nhận", sp.execute_sync({"action": "next"}))
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_playlist_title_match_is_case_insensitive_without_track_link(self):
        row, play = song_row(title="Miên Man", artist="Minh Huy", number=1)
        row.children = [child for child in row.children if child.element_info.name != "Miên Man"]
        scope = Element(children=[row])
        self.assertEqual(len(desktop.track_rows(scope, "miên man", "minh huy", playlist_only=True)), 1)
        self.assertTrue(desktop.song_button("Phát Miên Man của Minh Huy", "miên man"))
        self.assertFalse(desktop.song_button("Phát Miên Man (Piano) của Minh Huy", "miên man"))

    def test_spoken_playlist_variants_resolve_saved_library(self):
        saved = ("iu đời iu cả emm <3", object())
        entries = [saved, ("Suy hả? Vào đây…", object()), ("Thiên Hạ Nghe Gì", object())]
        for phrase in ["Yêu Đời Yêu Cả Em", "yeu doi yeu ca em", "yêu đời yêu các em", "yêu đời"]:
            with self.subTest(phrase=phrase):
                self.assertIs(desktop.choose_playlist(entries, phrase), saved)

    def test_close_playlist_names_require_disambiguation(self):
        with self.assertRaisesRegex(desktop.DesktopError, "nhiều playlist"):
            desktop.choose_playlist([("Yêu đời yêu cả em", object()), ("Yêu đời vui vẻ", object())], "yêu đời")
        with self.assertRaisesRegex(desktop.DesktopError, "nhiều playlist"):
            desktop.choose_playlist([("iu đời iu cả emm <3", object()), ("Yêu Đời Yêu Cả Em", object())], "yeu doi yeu ca em")
        self.assertIsNone(desktop.choose_playlist([("Thiên Hạ Nghe Gì", object())], "Yêu đời yêu cả em"))

    def test_playlist_alias_opens_library_without_global_search(self):
        api, main, _, _, _ = fixture()
        wanted = "iu đời iu cả emm <3"
        button = Element(wanted + " Danh sách phát • owner", "Button", invoke=lambda: setattr(
            main.element_info, "name", wanted + " - playlist by owner | Spotify"))
        api.root.children.append(Element("Chính", role="navigation", children=[button]))
        api.search = Mock()
        self.assertEqual(api.open_playlist("Yêu Đời Yêu Cả Em"), wanted)
        button.iface_invoke.Invoke.assert_called_once()
        api.search.assert_not_called()

    def test_command_word_is_not_required_in_title(self):
        row, _ = song_row(title="Yêu Em Rất Nhiều", artist="Hoàng Tôn", number=1)
        scope = Element(children=[row])
        self.assertEqual(len(desktop.track_rows(scope, "bài yêu em rất nhiều", playlist_only=True)), 1)
        self.assertEqual(desktop.row_song_title(row, "bài yêu em rất nhiều"), "Yêu Em Rất Nhiều")
        self.assertEqual(len(desktop.track_rows(scope, "yeu em rat nhieu", "hoang ton", playlist_only=True)), 1)

    def test_spoken_cho_chut_matches_actual_featured_title(self):
        title = "chờ chút... (feat. CONGB)"
        row, _ = song_row(title=title, artist='TINH HÀ "SAY HI", CONGB', number=2)
        # Spotify's playlist rows expose the title in the play button, often
        # without a track hyperlink (the album link is a different field).
        row.children = [child for child in row.children if "/track/" not in desktop.value(child)]
        scope = Element(children=[row])
        for requested in ("chờ chút", "Chờ chút", "cho chut", "bài chờ chút"):
            self.assertEqual(desktop.track_rows(scope, requested, playlist_only=True)[0][0], row)
            self.assertEqual(desktop.row_song_title(row, requested), title)
        self.assertEqual(desktop.choose_playlist([(PLAYLIST["name"], row)], "iu đời iu cả em")[0], PLAYLIST["name"])

    def test_feature_credit_matching_keeps_remix_and_longer_titles_distinct(self):
        self.assertTrue(desktop.song_title_matches("Chờ chút... (ft. CONGB)", "chờ chút"))
        self.assertFalse(desktop.song_title_matches("Chờ chút (Remix)", "chờ chút"))
        self.assertFalse(desktop.song_title_matches("Chờ chút (Live) (feat. CONGB)", "chờ chút"))
        self.assertFalse(desktop.song_title_matches("Chờ chút nữa (feat. CONGB)", "chờ chút"))
        self.assertFalse(desktop.song_title_matches("Chờ chút (feat. CONGB)", "Chờ chút (feat. Someone Else)"))

    def test_featured_song_uses_full_button_title_and_playlist_context(self):
        api, main, toggle, shuffle, now_song = fixture()
        title = "chờ chút... (feat. CONGB)"
        wanted = PLAYLIST["name"]
        def play_song():
            toggle.element_info.name = "Tạm dừng"
            now_song.element_info.name = title
            shuffle.element_info.name = "Bật tính năng Trộn bài thông minh cho " + wanted
        row, play = song_row(title=title, artist="Ca sĩ", number=2, invoke=play_song)
        main.children = [row]
        main.element_info.name = wanted + " - playlist by owner | Spotify"
        api.open_playlist = Mock(return_value=wanted)
        api.filter_playlist = Mock()
        self.assertIn(title, api.song("chờ chút", playlist=wanted))
        play.iface_invoke.Invoke.assert_called_once()
        api.filter_playlist.assert_not_called()

    def test_unquoted_telegram_commands_preserve_title_and_playlist(self):
        for phrase in ["Phát bài yêu em rất nhiều trong playlist Yêu Đời Yêu Cả Em", "bài yêu em rất nhiều trong playlist yêu đời yêu các em"]:
            parsed = sp.parse_command(phrase)
            self.assertEqual(parsed["song"], "yêu em rất nhiều")
            self.assertEqual(parsed["action"], "play")
            self.assertTrue(parsed["playlist"])

    def test_delayed_accessibility_value_is_not_an_input_failure(self):
        api, _, _, _, _ = fixture()
        field = Element("Bạn muốn phát nội dung gì?", "ComboBox")
        with patch.object(desktop, "value", side_effect=["old value", "requested"]), patch.object(desktop.time, "sleep"):
            api.set_text(field, "requested")
        field.type_keys.assert_called_once_with("{ENTER}", set_foreground=False)

    def test_unsupported_set_value_falls_back_to_literal_unicode_keyboard_input(self):
        api, _, _, _, _ = fixture()
        field = Element("Bạn muốn phát nội dung gì?", "ComboBox")
        field.iface_value.SetValue = Mock(side_effect=RuntimeError("unsupported"))
        with patch.object(desktop, "value", side_effect=["", "yêu em <3"]), patch.object(desktop.time, "monotonic", side_effect=[0, 0] + [1] * 30):
            api.set_text(field, "yêu em <3")
        self.assertEqual(field.type_keys.call_args_list[0].args, ("^ayêu em <3",))
        self.assertEqual(field.type_keys.call_args_list[1].args, ("{ENTER}",))

    def test_closed_spotify_is_started_once_then_waited_for(self):
        root, _, _, _, _ = fixture()
        gui = Mock()
        gui.IsIconic.return_value = False
        factory = Mock()
        factory.return_value.window.return_value.wrapper_object.return_value = root
        with patch.dict("sys.modules", {"win32gui": gui, "pywinauto": SimpleNamespace(Desktop=factory)}), \
             patch.object(desktop, "_spotify_windows", side_effect=[[], [], [(100, 42)]]), \
             patch.object(desktop, "_launch_spotify") as launch, patch.object(desktop.time, "sleep") as sleep:
            self.assertIs(desktop.connect(), root)
        launch.assert_called_once()
        self.assertEqual(sleep.call_count, 2)
        factory.return_value.window.assert_called_once_with(handle=42)

    def test_existing_minimized_spotify_is_restored_without_new_launch(self):
        gui = Mock()
        gui.IsIconic.return_value = True
        with patch.dict("sys.modules", {"win32gui": gui, "pywinauto": SimpleNamespace(Desktop=Mock())}), \
             patch.object(desktop, "_spotify_windows", return_value=[(100, 42)]), \
             patch.object(desktop, "_launch_spotify") as launch:
            desktop.connect()
        launch.assert_not_called()
        gui.ShowWindow.assert_called_once_with(42, 9)

    def test_failed_startup_times_out_without_relaunching(self):
        with patch.dict("sys.modules", {"win32gui": Mock(), "pywinauto": SimpleNamespace(Desktop=Mock())}), \
             patch.object(desktop, "_spotify_windows", return_value=[]), \
             patch.object(desktop, "_launch_spotify") as launch:
            with self.assertRaisesRegex(desktop.DesktopError, "chưa gửi lệnh phát"):
                desktop.connect(deadline=0)
        launch.assert_called_once()

    def test_launcher_prefers_installed_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "Spotify" / "Spotify.exe"
            executable.parent.mkdir()
            executable.write_bytes(b"")
            with patch.dict(os.environ, {"APPDATA": directory}), patch.object(os, "startfile") as start:
                desktop._launch_spotify()
            start.assert_called_once_with(str(executable))

    def test_store_installation_uses_registered_spotify_uri(self):
        registry = SimpleNamespace(HKEY_CLASSES_ROOT=1, OpenKey=Mock())
        registry.OpenKey.return_value = unittest.mock.MagicMock()
        with patch.dict("sys.modules", {"winreg": registry}), patch("pathlib.Path.is_file", return_value=False), \
             patch.object(os, "startfile") as start:
            desktop._launch_spotify()
        start.assert_called_once_with("spotify:")

    def test_missing_installation_never_opens_uri_chooser(self):
        registry = SimpleNamespace(HKEY_CLASSES_ROOT=1, OpenKey=Mock(side_effect=OSError("missing")))
        with patch.dict("sys.modules", {"winreg": registry}), patch("pathlib.Path.is_file", return_value=False), \
             patch.object(os, "startfile") as start:
            with self.assertRaisesRegex(desktop.DesktopError, "Chưa tìm thấy Spotify"):
                desktop._launch_spotify()
        start.assert_not_called()

    def test_loading_window_waits_for_player_controls(self):
        ready, _, _, _, _ = fixture()
        api = desktop.DesktopSpotify(Element())
        def load(*args):
            api.root.children = ready.root.children
        with patch.object(desktop.time, "sleep", side_effect=load) as sleep:
            api.wait_ready()
        sleep.assert_called_once()

    def test_login_required_reports_actual_blocker(self):
        api = desktop.DesktopSpotify(Element(children=[Element("Đăng nhập", "Button")]))
        with self.assertRaisesRegex(desktop.DesktopError, "chưa đăng nhập"):
            api.wait_ready()

    def test_unknown_action_and_missing_title_never_spawn(self):
        with patch.object(sp.subprocess, "Popen") as spawn:
            self.assertIn("không hợp lệ", sp.execute_sync({"action": "invalid"}))
            self.assertIn("bài nào", sp.execute_sync({"action": "play"}))
            self.assertIn("playlist nào", sp.execute_sync({"action": "playlist"}))
        spawn.assert_not_called()
        self.assertIn("Dùng /spotify", ops.produce("spotify", "invalid")["text"])


if __name__ == "__main__":
    unittest.main()
