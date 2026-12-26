"""Short-lived Windows UI Automation worker. Never imports or creates Qt widgets.

The parent terminates this process on timeout/ESC, including stuck COM calls.
Only the user's Spotify.exe window is targeted; no global media-key broadcasts.
"""
from __future__ import annotations

import json
from difflib import SequenceMatcher
import re
import sys
import time
import unicodedata

try:
    from _ctypes import COMError
except ImportError:  # Non-Windows test hosts
    class COMError(Exception):
        pass


class DesktopError(RuntimeError):
    pass


def norm(value):
    return unicodedata.normalize("NFC", str(value)).strip().casefold()


def name(element):
    return element.element_info.name or ""


def role(element):
    # UIA_AriaRolePropertyId (Microsoft UIAutomationClient.h).
    return str(element.element_info.element.GetCurrentPropertyValue(30101) or "")


def value(element):
    try:
        return str(element.iface_value.CurrentValue or "")
    except Exception:
        try:
            return str(element.iface_legacy_iaccessible.CurrentValue or "")
        except Exception:
            return ""


def links(scope):
    return [(name(e), value(e), e) for e in scope.descendants(control_type="Hyperlink")]


def song_names(text):
    text = str(text).strip().strip('"“”')
    stripped = re.sub(r"^(?:phát\s+)?bài(?:\s+hát)?\s+", "", text, flags=re.I)
    if norm(text) in {"bài", "bài hát"}:
        stripped = text
    return list(dict.fromkeys([text, stripped]))


def song_button(label, song):
    label, song = norm(label), norm(song)
    return label in {"phát " + song, "play " + song} or label.startswith(
        ("phát " + song + " của ", "play " + song + " by "))


def song_title_key(title):
    """Ignore a trailing featured-artist credit, keeping remix/live versions.

    Spoken titles commonly omit '(feat. Artist)'. This is a bounded title
    normalization, never a substring match against another song's name.
    """
    title = re.sub(r"\s*[\(\[]\s*(?:feat\.?|ft\.?|featuring)\s+[^\)\]]+[\)\]]\s*$",
                   "", str(title), flags=re.I)
    return playlist_key(title)


def song_title_matches(title, requested):
    return playlist_key(title) == playlist_key(requested) or (
        song_title_key(title) == playlist_key(requested))


def artist_key(artist):
    key = playlist_key(artist).replace(" ", "")
    # Observed Vietnamese speech transcription for the user's CoolKid request.
    return "coolkid" if key in {"coolkid", "kunkidd", "kunkid"} else key


def track_rows(scope, song, artist="", playlist_only=False, candidates=None):
    """Match names within a single row; command words are optional title prefixes."""
    found = []
    variants = song_names(song)
    for row in candidates if candidates is not None else scope.descendants(control_type="DataItem"):
        if role(row) != "row" or (playlist_only and not re.match(r"^\d+\s", name(row))):
            continue
        entries = links(row)
        titles = [text for text, url, _ in entries if "/track/" in url]
        artists = [text for text, url, _ in entries if "/artist/" in url]
        for button in row.descendants(control_type="Button"):
            match = re.match(r"^(?:Phát|Play) (.+?) (?:của|by) .+$", name(button), re.I)
            if match:
                titles.append(match[1])
        if artist and not any(artist_key(a) == artist_key(artist) for a in artists):
            continue
        matching = [title for title in titles if any(song_title_matches(title, v) for v in variants)]
        if matching:
            exact = any(playlist_key(t) == playlist_key(v) for t in matching for v in variants)
            found.append((not exact, row, artists, matching[0]))
    found.sort(key=lambda item: item[0])
    return [(row, artists) for _, row, artists, _ in found]


def row_song_title(row, requested):
    variants = song_names(requested)
    for text, url, _ in links(row):
        if "/track/" in url and any(song_title_matches(text, v) for v in variants):
            return text
    for button in row.descendants(control_type="Button"):
        match = re.match(r"^(?:Phát|Play) (.+?) (?:của|by) .+$", name(button), re.I)
        if match and any(song_title_matches(match[1], v) for v in variants):
            return match[1]
    return requested


def playlist_key(text):
    text = unicodedata.normalize("NFKD", norm(text)).replace("đ", "d")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"<\s*3", " ", text)
    words = re.findall(r"[a-z0-9]+", text)
    return " ".join("yeu" if re.fullmatch(r"i+u+|ye+u+", word) else
                    "em" if re.fullmatch(r"emm+", word) else word for word in words)


def choose_playlist(entries, wanted):
    """Resolve visible saved names; close competitors always require clarification."""
    exact = [entry for entry in entries if norm(entry[0]) == norm(wanted)]
    canonical = [entry for entry in entries if playlist_key(entry[0]) == playlist_key(wanted)]
    matches = exact or canonical
    if len(matches) > 1:
        raise DesktopError("Có nhiều playlist gần giống tên bạn nói: " + "; ".join(e[0] for e in matches[:4]) + ". Bạn muốn playlist nào?")
    if matches:
        return matches[0]
    key = playlist_key(wanted)
    if len(key) < 3:
        return None
    ranked = []
    for entry in entries:
        candidate = playlist_key(entry[0])
        score = SequenceMatcher(None, key, candidate).ratio()
        # A unique shortened name is useful, e.g. 'yêu đời' for a longer title.
        if len(key.split()) >= 2 and (candidate.startswith(key + " ") or " " + key + " " in " " + candidate + " "):
            score = max(score, .91)
        ranked.append((score, entry))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    if not ranked or ranked[0][0] < .78:
        return None
    near = [entry for score, entry in ranked if score >= .78 and ranked[0][0] - score < .12]
    if len(near) > 1:
        raise DesktopError("Có nhiều playlist gần giống tên bạn nói: " + "; ".join(e[0] for e in near[:4]) + ". Bạn muốn playlist nào?")
    return ranked[0][1]


def playlist_links(scope, wanted):
    unique = {}
    for text, url, element in links(scope):
        match = re.search(r"/playlist/([A-Za-z0-9]+)", url)
        if match and norm(text) == norm(wanted):
            unique.setdefault(match[1], element)
    if len(unique) > 1:
        raise DesktopError("Có nhiều playlist cùng tên; hãy dùng đường dẫn Spotify của playlist cần phát.")
    return list(unique.values())


class DesktopInput:
    """Visible input for the isolated Spotify worker, using vendored Freefall."""
    def __init__(self, root):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from vendor.freefall.src.freefall.act.windows import WindowsBackend, OSEvent
        self.backend = WindowsBackend()
        self.event = OSEvent
        self.root = root

    def guard(self, point=None):
        import win32gui
        hwnd = int(self.root.handle)
        hit = win32gui.WindowFromPoint(point) if point else None
        if win32gui.GetForegroundWindow() != hwnd or (point and (
                not hit or win32gui.GetAncestor(hit, 2) != hwnd)):
            raise DesktopError("Spotify bị che hoặc mất tiêu điểm, đã dừng thao tác.")

    def move(self, x, y):
        import win32gui
        self.guard((x, y))
        a, b = win32gui.GetCursorPos()
        for i in range(1, 13) if abs(a-x)+abs(b-y) > 3 else ():
            t = i / 12
            self.backend.post(self.event("mouse_move", x=a+(x-a)*t, y=b+(y-b)*t))
            time.sleep(.012)
        self.guard((x, y))
        u, v = win32gui.GetCursorPos()
        if abs(u-x) > 2 or abs(v-y) > 2:
            raise DesktopError("Con trỏ đã di chuyển khỏi mục Spotify.")

    def click(self, element):
        p = element.rectangle().mid_point()
        self.move(p.x, p.y)
        r = element.rectangle()
        if not (r.left <= p.x < r.right and r.top <= p.y < r.bottom and element.is_enabled()):
            raise DesktopError("Vị trí mục Spotify đã thay đổi, chưa bấm.")
        self.guard((p.x, p.y))
        try:
            self.backend.post(self.event("mouse_down"))
        finally:
            self.backend.post(self.event("mouse_up"))

    def key(self, key):
        self.guard()
        try:
            self.backend.post(self.event("key_down", key=key))
        finally:
            self.backend.post(self.event("key_up", key=key))


class DesktopSpotify:
    def __init__(self, root, deadline=None, driver=None):
        self.driver = driver
        self.root = root
        self.deadline = time.monotonic() + 20 if deadline is None else deadline
        self.bar = None
        self.main = None

    def check(self):
        if time.monotonic() >= self.deadline:
            raise DesktopError("Spotify Desktop hết thời gian chờ. Chưa xác nhận kết quả; không tự thử lại thao tác.")

    def dismiss_popup(self):
        for attempt in range(3):
            try:
                return self._dismiss_popup()
            except COMError:
                if attempt == 2:
                    raise
                time.sleep(.1)

    def _dismiss_popup(self):
        # Never click a generic Close on the app, a consent or a purchase.
        for kind in ("Window", "Group", "Pane", "Custom"):
            for panel in self.root.descendants(control_type=kind):
                try:
                    modal = role(panel) in ("dialog", "alertdialog")
                except COMError:
                    continue
                if not modal:
                    continue
                labels = ["Để sau", "Lúc khác", "Không phải bây giờ", "Không, cảm ơn",
                          "Not now", "No thanks", "Maybe later", "Dismiss", "Bỏ qua"]
                buttons = self.buttons(panel, labels)
                if not buttons:
                    copy = " ".join([name(panel)] + [name(t) for t in panel.descendants(control_type="Text")])
                    if re.search(r"premium|quảng cáo|ưu đãi|sponsored|advertisement|free trial", copy, re.I):
                        buttons = self.buttons(panel, ["Đóng", "Close", "Đóng hộp thoại", "Close dialog"])
                if len(buttons) == 1:
                    self.check()
                    if self.driver:
                        self.driver.click(buttons[0])
                    else:
                        buttons[0].iface_invoke.Invoke()
                    for _ in range(12):
                        time.sleep(.1)
                        try:
                            if panel not in self.root.descendants(control_type=kind):
                                break
                        except COMError:
                            break
                    else:
                        raise DesktopError("Hộp thoại Spotify vẫn còn, đã dừng trước khi bấm phát.")
                    self.main = self.bar = None
                    return True
        return False

    def wait(self, predicate, message):
        while True:
            self.check()
            try:
                result = predicate()
            except COMError:
                self.main = self.bar = None
                result = None
            if result:
                return result
            if self.driver:
                self.dismiss_popup()
            time.sleep(.2)

    def scope(self, which):
        cached = self.bar if which == "bar" else self.main
        if cached is not None:
            return cached
        for element in self.root.descendants(control_type="Group"):
            if which == "bar" and norm(name(element)) in {norm("Thanh Đang phát"), "now playing bar"}:
                self.bar = element
                return element
            if which == "main" and role(element) == "main":
                self.main = element
                return element
        raise DesktopError("Không đọc được giao diện Spotify Desktop. Hãy mở Spotify và đăng nhập.")

    def wait_ready(self):
        """A visible window may still be loading; wait before doing the command."""
        while True:
            self.check()
            try:
                main, bar = self.scope("main"), self.scope("bar")
                if self.buttons(bar, ["Phát", "Play", "Tạm dừng", "Pause"]):
                    return
            except DesktopError:
                pass
            if self.driver and self.dismiss_popup():
                continue
            if self.buttons(self.root, ["Đăng nhập", "Log in", "Login"]):
                raise DesktopError("Spotify đã mở nhưng chưa đăng nhập. Hãy đăng nhập một lần để Jarvis điều khiển nhạc.")
            time.sleep(.2)

    def buttons(self, scope, labels):
        wanted = {norm(label) for label in labels}
        return [b for b in scope.descendants(control_type="Button") if norm(name(b)) in wanted]

    def invoke(self, element):
        self.check()
        if not element.is_enabled():
            raise DesktopError("Nút Spotify hiện bị vô hiệu hóa; chưa thực hiện thao tác.")
        if self.driver:
            self.dismiss_popup()
            self.driver.click(element)
        else:
            element.iface_invoke.Invoke()

    def state(self):
        bar = self.scope("bar")
        playing = bool(self.buttons(bar, ["Tạm dừng", "Pause"]))
        paused = bool(self.buttons(bar, ["Phát", "Play"]))
        if not playing and not paused:
            raise DesktopError("Không xác định được trạng thái phát của Spotify; chưa gửi lệnh.")
        groups = bar.descendants(control_type="Group")
        now = next((g for g in groups if name(g).startswith(("Đang phát:", "Now playing:"))), None)
        entries = links(now) if now is not None else []
        song = next((text for text, url, _ in entries if "/track/" in url or "/album/" in url), "")
        artists = [text for text, url, _ in entries if "/artist/" in url]
        progress = None
        for slider in bar.descendants(control_type="Slider"):
            if norm(name(slider)) in {norm("Thay đổi tiến trình"), "seek", "playback position"}:
                try:
                    progress = float(slider.iface_range_value.CurrentValue)
                except Exception:
                    pass
        return {"song": song, "artists": artists, "playing": playing, "progress": progress}

    @staticmethod
    def describe(state):
        return state["song"] + (" — " + ", ".join(state["artists"]) if state["artists"] else "")

    def current(self):
        state = self.state()
        if not state["song"]:
            return "Spotify chưa hiển thị bài đang phát."
        return ("Đang phát: " if state["playing"] else "Đang tạm dừng: ") + self.describe(state) + "."

    def control(self, action):
        before = self.state()
        if action in {"pause", "resume"}:
            target = action == "resume"
            if before["playing"] == target:
                return "Spotify đang phát nhạc rồi." if target else "Spotify đang tạm dừng rồi."
            labels = ["Phát", "Play"] if target else ["Tạm dừng", "Pause"]
        else:
            labels = ["Tiếp", "Next"] if action == "next" else ["Trước", "Previous"]
        buttons = self.buttons(self.scope("bar"), labels)
        if len(buttons) != 1:
            raise DesktopError("Không xác định được nút điều khiển Spotify; chưa gửi lệnh.")
        self.invoke(buttons[0])
        if action in {"pause", "resume"}:
            self.wait(lambda: self.state()["playing"] == target, "state")
            return "Đã tiếp tục nhạc trên Spotify Desktop." if target else "Đã tạm dừng Spotify Desktop."
        rewound = False
        def changed():
            nonlocal rewound
            after = self.state()
            if after["song"] and (after["song"], after["artists"]) != (before["song"], before["artists"]):
                return "Đã chuyển bài: " + self.describe(after) + "."
            old, new = before["progress"], after["progress"]
            if action == "previous" and not rewound and old is not None and new is not None and old > new + 2000:
                # Spotify's first Previous press restarts a track after 3s.
                # Only after observing that rewind, press again to reach the
                # previous track. Never repeat an unconfirmed click.
                rewound = True
                self.invoke(buttons[0])
            return None
        return self.wait(changed, "track change")

    def set_text(self, element, text, submit=True):
        self.check()
        self.root.set_focus()
        if self.driver:
            self.dismiss_popup()
            self.driver.click(element)
            time.sleep(.15)
        element.set_focus()
        try:
            element.iface_value.SetValue(text)
        except Exception:
            pass  # Some Chromium providers expose Value but reject SetValue.

        def accepted(seconds):
            until = min(self.deadline, time.monotonic() + seconds)
            while True:
                self.check()
                if value(element) == text:
                    return True
                if time.monotonic() >= until:
                    return False
                time.sleep(.05)

        # React updates the accessibility value asynchronously; an immediate
        # comparison falsely reported failure even though text reached Spotify.
        if not accepted(.6):
            focused = element.element_info.element.CurrentHasKeyboardFocus or any(
                child.element_info.element.CurrentHasKeyboardFocus for child in element.descendants())
            if not focused:
                raise DesktopError("Ô tìm kiếm Spotify không giữ tiêu điểm; chưa gửi phím.")
            escaped = "".join("{" + ch + "}" if ch in "{}+^%~()" else ch for ch in text)
            element.type_keys("^a" + escaped, with_spaces=True, set_foreground=False, vk_packet=True, pause=.01)
            if not accepted(1.2):
                raise DesktopError("Không xác nhận được nội dung ô tìm kiếm Spotify; chưa gửi lệnh phát.")
        focused = element.element_info.element.CurrentHasKeyboardFocus or any(
            child.element_info.element.CurrentHasKeyboardFocus for child in element.descendants())
        if not focused and self.driver:
            element.set_focus()
            time.sleep(.15)
            focused = element.element_info.element.CurrentHasKeyboardFocus
        if not focused:
            raise DesktopError("Ô tìm kiếm Spotify không giữ tiêu điểm; chưa gửi phím.")
        self.check()
        if submit:
            if self.driver:
                self.driver.key("return")
            else:
                element.type_keys("{ENTER}", set_foreground=False)

    def search(self, query):
        labels = {norm("Bạn muốn phát nội dung gì?"), "what do you want to play?", "search"}
        fields = [e for e in self.root.descendants(control_type="ComboBox") if norm(name(e)) in labels]
        if len(fields) != 1:
            raise DesktopError("Không tìm thấy ô tìm kiếm Spotify Desktop.")
        self.set_text(fields[0], query)
        def ready():
            title = norm(name(self.scope("main")))
            return norm(query) in title and ("search" in title or "tìm kiếm" in title)
        self.wait(ready, "search page")

    def open_playlist(self, wanted):
        direct = re.fullmatch(r"(?:spotify:playlist:|https://open\.spotify\.com/(?:intl-[^/]+/)?playlist/)([A-Za-z0-9]+)(?:\?[^ ]*)?", wanted)
        if direct:
            import os
            old_title = name(self.scope("main"))
            known = [text for text, url, _ in links(self.root) if re.search(r"/playlist/" + re.escape(direct[1]) + r"(?:[?/#]|$)", url)]
            expected = known[0] if known else ""
            os.startfile("spotify:playlist:" + direct[1])
            self.wait(lambda: (norm(expected) in norm(name(self.scope("main"))) if expected else
                               name(self.scope("main")) != old_title) and "playlist" in norm(name(self.scope("main"))), "playlist page")
            return self.playlist_title()
        # Prefer a saved library entry, including playlists absent from public search.
        library = [g for g in self.root.descendants(control_type="Group") if role(g) == "navigation"]
        entries = []
        for scope in library:
            for button in scope.descendants(control_type="Button"):
                match = re.match(r"^(.+?)\s+(?:Danh sách phát|Playlist)\s*•", name(button), re.I)
                if match:
                    entries.append((match[1], button))
        selected = choose_playlist(entries, wanted)
        if selected:
            wanted, button = selected
            if norm(self.playlist_title()) != norm(wanted):
                self.invoke(button)
        else:
            self.search(wanted)
            result = self.wait(lambda: playlist_links(self.scope("main"), wanted), "playlist search")
            self.invoke(result[0])
        self.wait(lambda: norm(wanted) in norm(name(self.scope("main")))
                  and "playlist" in norm(name(self.scope("main"))), "playlist page")
        return wanted

    def playlist_title(self):
        title = name(self.scope("main"))
        return re.split(r" - playlist by | - playlist của ", title, maxsplit=1)[0]

    def filter_playlist(self, song):
        main = self.scope("main")
        buttons = self.buttons(main, ["Tìm kiếm danh sách phát", "Search in playlist", "Search this playlist"])
        if buttons:
            self.invoke(buttons[0])
        def field():
            elements = main.descendants(control_type="Edit") + main.descendants(control_type="ComboBox")
            return next((e for e in elements if any(word in norm(name(e)) for word in ["tìm kiếm", "search"])), None)
        self.set_text(self.wait(field, "playlist search field"), song)

    def clear_playlist_filter(self):
        """Remove an existing filter without pressing Enter or starting a song."""
        main = self.scope("main")
        fields = main.descendants(control_type="Edit") + main.descendants(control_type="ComboBox")
        fields = [field for field in fields if any(
            word in norm(name(field)) for word in ("tìm kiếm", "search"))]
        if len(fields) > 1:
            raise DesktopError("Có nhiều ô lọc playlist; chưa gửi lệnh phát.")
        if fields and value(fields[0]):
            self.set_text(fields[0], "", submit=False)
            # Chromium can update the field before its virtual list. Give the
            # list's debounce one frame before reading or scrolling its rows.
            time.sleep(.3)
            self.check()

    def viewport(self):
        rect = self.scope("main").rectangle()
        if self.driver:
            # Chromium offsets main by scrollTop in search. The library and
            # player stay fixed and define the actual visible content height.
            nav = next(g for g in self.root.descendants(control_type="Group") if role(g) == "navigation")
            rect.top, rect.bottom = nav.rectangle().top, nav.rectangle().bottom
        return rect

    def wheel_playlist(self, amount):
        """Mouse-wheel fallback for Chromium views without UIA ScrollPattern.

        Focus and hit-test the playlist's own window before injecting input;
        never send a wheel to whatever application happens to be in front.
        """
        import win32gui
        from pywinauto import mouse
        self.check()
        if not self.driver:
            self.root.set_focus()
        rectangle = self.viewport()
        x = (rectangle.left + rectangle.right) // 2
        y = (rectangle.top + rectangle.bottom) // 2
        hwnd = int(self.root.handle)
        hit = win32gui.WindowFromPoint((x, y))
        if (win32gui.GetForegroundWindow() != hwnd or
                win32gui.GetAncestor(hit, 2) != hwnd):
            raise DesktopError("Vùng cuộn Spotify đang bị cửa sổ khác che; chưa gửi thao tác chuột.")
        self.check()
        if self.driver:
            self.driver.move(x, y)
            self.driver.backend.post(self.driver.event("scroll", dy=amount))
            time.sleep(.21)
        else:
            mouse.scroll(coords=(x, y), wheel_dist=amount)

    def playlist_song_rows(self, song, artist=""):
        """Find a track by scrolling the full playlist, preserving its queue.

        The small playlist search is a playback filter: starting a result
        there queues only matching tracks. Never use it to locate a song.
        """
        self.clear_playlist_filter()
        main = self.scope("main")

        if self.driver:
            self.dismiss_popup()
            return self.scroll_rows(song, artist, self.playlist_title())

        def visible_rows():
            return [row for row in main.descendants(control_type="DataItem")
                    if role(row) == "row" and re.match(r"^\d+\s", name(row))]

        # Opening a saved playlist can expose its heading before the rows load.
        self.wait(visible_rows, "playlist rows")

        def matches():
            return track_rows(main, song, artist, playlist_only=True)

        found = matches()
        if found:
            return found

        rows = visible_rows()
        candidates = []
        if rows:
            parent = rows[0]
            for _ in range(16):
                try:
                    parent = parent.parent()
                    if parent is None:
                        break
                    candidates.append(parent)
                    if parent == main:
                        break
                except Exception:
                    break
        candidates.append(main)
        scroller = None
        for candidate in candidates:
            try:
                interface = candidate.iface_scroll
                if interface.CurrentVerticallyScrollable:
                    scroller = interface
                    break
            except Exception:
                continue
        if scroller is None:
            desktop = self
            class WheelScroller:
                # No native scroll percentage is exposed. End-of-list is
                # confirmed by unchanged rows after repeated wheel movements.
                CurrentVerticalScrollPercent = 0

                def SetScrollPercent(self, horizontal, vertical):
                    desktop.wheel_playlist(200)

                def Scroll(self, horizontal, vertical):
                    desktop.wheel_playlist(-7)

            scroller = WheelScroller()

        def signature():
            return tuple(name(row) for row in visible_rows())

        def scroll_and_wait(operation):
            before = signature()
            self.check()
            operation()
            until = min(self.deadline, time.monotonic() + 1.2)
            while signature() == before and time.monotonic() < until:
                self.check()
                time.sleep(.05)
            return signature() != before

        # Start at the top so tracks above the current viewport are included.
        scroll_and_wait(lambda: scroller.SetScrollPercent(-1.0, 0.0))
        unchanged = 0
        while True:
            self.check()
            found = matches()
            if found:
                return found
            if scroller.CurrentVerticalScrollPercent >= 100:
                break
            # UIA ScrollAmount: NoAmount=2 (horizontal), LargeIncrement=3.
            if not scroll_and_wait(lambda: scroller.Scroll(2, 3)):
                # Virtualized rows can stay identical while scrolling past
                # the playlist header or its overscan buffer. Keep moving.
                unchanged += 1
                if unchanged >= 3:
                    break
            else:
                unchanged = 0
        raise DesktopError("Đã cuộn playlist nhưng chưa tìm thấy đúng tên bài và ca sĩ; chưa phát bài khác.")

    def scroll_rows(self, song, artist, playlist=""):
        """Scan overlapping viewports, including hovered rows without an index."""
        for attempt in range(3):
            try:
                return self._scan(song, artist, playlist)
            except COMError:
                # Chromium recycled a row. Only repeat observation/scroll,
                # never dispatch another play click from a retry handler.
                self.main = None
                if attempt == 2:
                    raise
                time.sleep(.25)

    def _scan(self, song, artist, playlist):
        previous = None
        stalled = 0
        self.wheel_playlist(2000)
        # Chromium may briefly expose the old virtual rows during a long jump.
        time.sleep(.4)
        last_check = time.monotonic()
        while True:
            self.check()
            main = self.scope("main")
            area = self.viewport()
            scope = main
            if playlist:
                grids = [g for g in main.descendants(control_type="DataGrid")
                         if norm(name(g)) == norm(playlist)]
                if len(grids) != 1:
                    self.dismiss_popup()
                    time.sleep(.15)
                    continue
                scope = grids[0]
                if previous is None and scope.rectangle().top < area.top:
                    self.dismiss_popup()
                    self.wheel_playlist(2000)
                    time.sleep(.3)
                    continue
            source = scope.children(control_type="DataItem") if playlist else scope.descendants(control_type="DataItem")
            rows = [r for r in source if role(r) == "row"]
            if not rows:
                self.dismiss_popup()
                time.sleep(.2)
                continue
            top = area.top + (130 if playlist else 80)
            visible = [r for r in rows if top <= r.rectangle().mid_point().y < area.bottom-20]
            keys = [song_title_key(v) for v in song_names(song)]
            likely = [r for r in visible if any(k in playlist_key(name(r)) for k in keys)]
            matches = track_rows(scope, song, artist, candidates=likely)
            if matches:
                return matches
            signature = tuple((name(r)[:60], r.rectangle().top) for r in visible)
            stalled = stalled + 1 if signature == previous else 0
            previous = signature
            if time.monotonic() - last_check > 1:
                last_check = time.monotonic()
                if self.dismiss_popup():
                    stalled = 0
                    continue
            if playlist and rows and scope.rectangle().bottom < top:
                raise DesktopError("Đã đến cuối playlist, chưa tìm thấy bài.")
            if stalled >= 2:
                if self.dismiss_popup():
                    stalled = 0
                    continue
                raise DesktopError("Đã cuộn nhưng chưa tìm thấy đúng bài và ca sĩ trên Spotify.")
            self.wheel_playlist(-max(1, min(5, (area.bottom-top-60)//125)))

    def playlist_active(self, title):
        if not self.state()["playing"]:
            return False
        if self.buttons(self.scope("main"), ["Tạm dừng " + title, "Pause " + title]):
            return True
        return any(norm(name(b)).endswith(" " + norm(title)) and any(word in norm(name(b)) for word in ["trộn", "shuffle"])
                   for b in self.scope("bar").descendants(control_type="Button"))

    def play_playlist(self, wanted):
        title = self.open_playlist(wanted)
        self.clear_playlist_filter()
        labels = ["Phát " + title, "Play " + title, "Phát", "Play"]
        buttons = self.wait(lambda: self.buttons(self.scope("main"), labels), "playlist play button")
        if len(buttons) != 1:
            raise DesktopError("Không xác định được nút phát playlist; chưa gửi lệnh.")
        self.invoke(buttons[0])
        self.wait(lambda: self.playlist_active(title), "playlist playback")
        return "Spotify Desktop đang phát playlist " + title + "."

    def song(self, song, artist="", playlist="", search_only=False):
        if playlist:
            playlist = self.open_playlist(playlist)
            rows = self.playlist_song_rows(song, artist)
        else:
            self.search(song_names(song)[-1] + (" " + artist if artist else ""))
            if self.driver:
                time.sleep(.5)
                self.dismiss_popup()
                rows = self.scroll_rows(song, artist)
            else:
                rows = self.wait(lambda: track_rows(self.scope("main"), song, artist), "song search")
        row, artists = rows[0]
        exact_rows = [(candidate, singers) for candidate, singers in rows
                      if any(playlist_key(row_song_title(candidate, song)) == playlist_key(v)
                             for v in song_names(song))]
        if exact_rows:
            row, artists = exact_rows[0]
        elif len({(playlist_key(row_song_title(candidate, song)), tuple(map(playlist_key, singers)))
                  for candidate, singers in rows}) > 1:
            raise DesktopError("Có nhiều phiên bản của bài này trong danh sách; hãy nói thêm ca sĩ hoặc tên phiên bản. Chưa phát bài.")
        song = row_song_title(row, song)
        label = song + (" — " + ", ".join(artists) if artists else "")
        if search_only:
            return "Tìm thấy trên Spotify Desktop, chưa phát: " + label + "."
        def matches(state):
            return (state["playing"] and norm(state["song"]) == norm(song)
                    and (not artist or any(artist_key(a) == artist_key(artist) for a in state["artists"]))
                    and (not playlist or self.playlist_active(playlist)))

        if not matches(self.state()):
            buttons = [b for b in row.descendants(control_type="Button") if song_button(name(b), song)]
            if not buttons and any("/track/" in url and song_title_matches(t, song) for t, url, _ in links(row)):
                buttons = self.buttons(row, ["Phát", "Play"])
            if len(buttons) != 1:
                raise DesktopError("Không xác định được nút phát đúng bài, chưa gửi lệnh.")
            self.invoke(buttons[0])

        baseline = None
        def playing():
            nonlocal baseline
            state = self.state()
            if not matches(state):
                baseline = None
                return False
            if not self.driver and state["progress"] is None:
                return True
            progress = state["progress"]
            if progress is None:
                return False
            if baseline is None or progress < baseline:
                baseline = progress
            return progress > baseline

        self.wait(playing, "requested song playback")
        return "Đang phát trên Spotify Desktop: " + label + (" trong playlist " + playlist if playlist else "") + "."

    def execute(self, parameters):
        action = parameters.get("action", "current")
        if action == "current":
            return self.current()
        if action in {"pause", "resume", "next", "previous"}:
            return self.control(action)
        if action == "playlist":
            return self.play_playlist(str(parameters.get("playlist") or "").strip())
        if action in {"play", "search"}:
            return self.song(str(parameters.get("song") or "").strip(), str(parameters.get("artist") or "").strip(),
                             str(parameters.get("playlist") or "").strip(), search_only=action == "search")
        raise DesktopError("Lệnh Spotify không hợp lệ.")


def _spotify_windows():
    import psutil
    import win32gui
    import win32process
    handles = []
    def visit(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        try:
            if psutil.Process(pid).name().casefold() == "spotify.exe":
                rect = win32gui.GetWindowRect(hwnd)
                handles.append(((rect[2] - rect[0]) * (rect[3] - rect[1]), hwnd))
        except (psutil.Error, OSError):
            pass
    win32gui.EnumWindows(visit, None)
    return handles


def _launch_spotify():
    import os
    from pathlib import Path
    for base in [os.environ.get("APPDATA"), os.environ.get("LOCALAPPDATA"),
                 os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")]:
        if base:
            executable = Path(base) / "Spotify" / "Spotify.exe"
            if executable.is_file():
                # Shell launch of the existing GUI app, with no suppressed child output.
                os.startfile(str(executable))
                print("Spotify Desktop launch requested via installed executable.", file=sys.stderr)
                return
    # Microsoft Store installations expose a registered URI instead of the
    # traditional executable. Check registration first to avoid an Open With dialog.
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"spotify\shell\open\command"):
            pass
    except OSError:
        raise DesktopError("Chưa tìm thấy Spotify đã cài trên máy. Hãy cài Spotify Desktop trước.")
    os.startfile("spotify:")
    print("Spotify Desktop launch requested via registered Spotify URI.", file=sys.stderr)


def connect(deadline=None):
    import win32gui
    from pywinauto import Desktop
    deadline = time.monotonic() + 20 if deadline is None else deadline
    handles = _spotify_windows()
    if not handles:
        _launch_spotify()  # once only; starting a process does not establish readiness
        while not handles:
            if time.monotonic() >= deadline:
                raise DesktopError("Đã yêu cầu mở Spotify nhưng chưa thấy cửa sổ sẵn sàng; chưa gửi lệnh phát và không tự mở lặp lại.")
            time.sleep(.2)
            handles = _spotify_windows()
    _, hwnd = max(handles)
    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, 9)  # SW_RESTORE
    return Desktop(backend="uia").window(handle=hwnd).wrapper_object()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        parameters = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        deadline = time.monotonic() + min(68, max(1, float(parameters.get("_timeout_s", 20))))
        root = connect(deadline)
        player = DesktopSpotify(root, deadline=deadline, driver=DesktopInput(root))
        if parameters.get("action") != "current":
            root.set_focus()
            time.sleep(.25)
            player.dismiss_popup()
        player.wait_ready()
        result = player.execute(parameters)
    except DesktopError as exc:
        result = str(exc)
    except ImportError:
        result = "Spotify Desktop cần pywinauto và pywin32 đã có trong requirements.txt; hãy chạy bộ cài Jarvis."
    except Exception as exc:
        import traceback
        print("Spotify UI Automation failed:", type(exc).__name__,
              [(f.name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)], file=sys.stderr)
        result = "Không điều khiển được giao diện Spotify Desktop; chưa xác nhận thao tác hoàn tất."
    print(json.dumps({"message": result}, ensure_ascii=False))


if __name__ == "__main__":
    main()
