"""Bounded visual operations for common local requests. No model, browser API or shell launcher."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import json
import re
import time
from urllib.parse import parse_qs, urlsplit

from core.desktop import DesktopError, VisualRecovery
from core.local_turn import fold

# Public landing pages. Select editors by the visible UI, never by a fixed pixel.
SITES = {
    "chatgpt": "chatgpt.com", "youtube": "www.youtube.com",
    "gemini": "gemini.google.com", "google": "www.google.com",
    "wikipedia": "www.wikipedia.org", "bing": "www.bing.com",
    "duckduckgo": "duckduckgo.com", "github": "github.com",
    "reddit": "www.reddit.com", "perplexity": "www.perplexity.ai",
    "grok": "grok.com", "claude": "claude.ai", "copilot": "copilot.microsoft.com",
}
ALIASES = {"chat gpt":"chatgpt", "you tube":"youtube", "google gemini":"gemini",
           "duck duck go":"duckduckgo", "git hub":"github", "google search":"google"}
APPS = {"google chrome": "chrome", "firefox": "firefox", "microsoft edge": "msedge",
        "calculator": "calculatorapp", "paint": "mspaint", "notepad": "notepad"}


@dataclass(frozen=True)
class Task:
    app: str
    site: str = ""
    text: str = ""
    previous: str = ""
    search: bool = False
    play_back: bool = False
    action: str = "open"


def match_request(request):
    """Only consume single-purpose instructions. Leave compound requests to Live."""
    # Speech transcripts rarely have quotes. Extract only bounded, explicit
    # dictation or search phrases, retaining accents and case from the user.
    if not any(c in request for c in '"“”') and not re.search(r"[\r\n]", request):
        spoken_search = re.fullmatch(
            r'(?:jarvis[, ]+)?(?:hãy )?tìm (?:kiếm )?(?:video )?(?:về )?'
            r'(?P<query>[^,;!?]{1,180}?) trên you ?tube[.!?]?', request.strip(), re.I)
        if spoken_search and not re.search(r"\b(va|roi|sau do|bam|gui)\b", fold(spoken_search["query"])):
            request = f'Tìm video "{spoken_search["query"]}" trên YouTube'
        dictated = re.fullmatch(
            r'(?P<head>.+? (?:nhập|gõ|điền) (?:nội dung|câu|prompt|văn bản|từ khóa)\s*(?:là|:)\s*)'
            r'(?P<text>.+?)(?:,? (?:không gửi|chưa gửi))?[.]?', request.strip(), re.I)
        if dictated and not re.search(r"\b(roi|va gui|sau do|nhan enter|bam gui)\b", fold(dictated["text"])):
            request = f'{dictated["head"]} "{dictated["text"]}"'
    quoted = re.findall(r'["“]([^"”\r\n]+)["”]', request)
    words = fold(re.sub(r'["“][^"”\r\n]+["”]', ' quoted ', request))
    simple = re.sub(r"^(?:hey )?(?:jarvis (?:oi )?)?(?:hay |vui long |please )?", "", words)
    if re.fullmatch(r"(?:dong|tat|close) (?:bot |cac )?(?:tab|the)(?: trong| moi| thu nghiem)?(?: (?:tren|trong) (?:trinh duyet |google )?chrome| trong trinh duyet)?",simple):
        return Task("Google Chrome", action="trim")
    if re.fullmatch(r"(?:mo|open) (?:tab moi|the moi|new tab)(?: tren (?:google )?chrome)?",simple):
        return Task("Google Chrome",action="new_tab")
    window = re.fullmatch(r"(dong|tat|close|thu nho|minimize) (?:ung dung |app |phan mem |cua so )?(.+?)(?: dang thu nho)?",simple)
    if window:
        target = _installed(window[2])
        if target:
            return Task(target,action="minimize" if window[1] in ("thu nho","minimize") else "close")
        return None
    match = re.fullmatch(r"(?:hey )?(?:jarvis (?:oi )?)?(?:toi muon |hay |vui long |please |giup toi )*"
                         r"(?:mo|open|launch|khoi dong|truy cap|bat|vao|chay) "
                         r"(?:(?:ung dung|phan mem|app|trang web|website|web) )?(.+)", words)
    play_back = bool(re.search(r"\bcuon\b.*\b(?:phat|mo)\b.*\b(?:back|quay lai)\b", words))
    if play_back:
        words = re.sub(r" (?:roi |va )?(?:tu )?cuon\b.*$", "", words)
    search = re.fullmatch(
        r"(?:hey )?(?:jarvis (?:oi )?)?(?:hay |vui long )?(?:mo you ?tube (?:va |roi )?)?"
        r"tim (?:kiem )?(?:video )?(?:(?:tren )?you ?tube )?quoted(?: tren you ?tube)?", words)
    if (search and re.search(r"\byou ?tube\b", words) and len(quoted) == 1
            and 0 < len(quoted[0].strip()) <= 200 and not re.search(r"[\x00-\x1f]", quoted[0])):
        return Task("Google Chrome", "youtube", quoted[0].strip(), search=True, play_back=play_back)
    if not match:
        return None
    target = re.sub(r" (giup toi|cho toi|giup minh|cho minh|di|nhe|please)$", "", match[1])
    target = re.sub(r"^(?:google chrome|chrome) (?:va |roi |de )?(?:mo |vao |truy cap )?", "", target)
    for alias in sorted({**ALIASES, **SITES}, key=len, reverse=True):
        if target != alias and not target.startswith(alias + " "):
            continue
        site = ALIASES.get(alias, alias)
        rest = target[len(alias):].strip()
        if site == "google" and rest.startswith("chrome"):
            break
        rest = re.sub(r"^(?:web )?(?:(?:tren|bang|trong|on|in) (?:trinh duyet )?(?:google chrome|chrome|google)\b)?", "", rest+" ").strip()
        if not rest:
            return Task("Google Chrome", site)
        if (len(quoted) == 2 and re.fullmatch(
                r"(?:(?:va|roi) )?(?:viet them|noi them|append) quoted (?:vao sau|sau|after) (?:ban nhap )?quoted(?: khong gui)?", rest)
                and all(0 < len(q) <= 600 and not re.search(r"[\x00-\x1f]", q) for q in quoted)):
            return Task("Google Chrome", site, quoted[0], quoted[1])
        if (not re.match(r"^(?:(?:va|roi|sau do|tu|and|then|bam vao o chat|click vao o chat) )*"
                         r"(?:dien|nhap|go|type|fill|soan)\b", rest)
                or re.search(r"\b(?:gui di|roi gui|va gui|and send|nhan enter|press enter|submit|dang nhap|phat video)\b", rest)):
            return None
        if len(quoted) == 1 and len(quoted[0]) <= 600 and not re.search(r"[\x00-\x1f]", quoted[0]):
            return Task("Google Chrome", site, quoted[0].strip())
        if not quoted and re.search(r"\b(?:bat ky|bat ki|tuy y|any prompt)\b", rest):
            return Task("Google Chrome", site, "Vì sao bầu trời có màu xanh?")
        return None

    app = None if quoted else _installed(target)
    return Task(app) if app else None


def _installed(target):
    if len(target) < 2 or len(target) > 80:
        return None
    from core import installed_apps
    name = {"chrome":"google chrome", "may tinh":"calculator", "edge":"microsoft edge"}.get(target, target)
    matches = {a.name for a in installed_apps.catalog()
               if fold(a.name).replace(" ", "") == name.replace(" ", "")}
    if len(matches) != 1:
        return None
    app = matches.pop()
    if re.search(r"\b(uninstall|remove|setup|install|shutdown|restart|reset|cmd|powershell|terminal)\b", fold(app)):
        return None
    if re.fullmatch(r"[\w .()+-]{2,80}", app):
        return app
    return None


def _process():
    import psutil
    import win32gui as win
    import win32process
    try:
        hwnd = win.GetForegroundWindow()
        if not hwnd or win.IsIconic(hwnd):
            return ""
        return psutil.Process(win32process.GetWindowThreadProcessId(hwnd)[1]).name().lower().removesuffix(".exe")
    except (psutil.Error, OSError):
        return ""


def _shortcut_list():
    import win32gui as win
    lists = []
    def visit(hwnd, _):
        if win.GetClassName(hwnd) in ("Progman", "WorkerW"):
            view = win.FindWindowEx(hwnd, 0, "SHELLDLL_DefView", None)
            if view:
                items = win.FindWindowEx(view, 0, "SysListView32", None)
                if items and win.IsWindowVisible(items):
                    lists.append(items)
    win.EnumWindows(visit, None)
    return lists[0] if len(lists) == 1 else 0


def _domain(address):
    if not address:
        return ""
    parsed = urlsplit(address if "://" in address else "https://" + address)
    return (parsed.hostname or "").removeprefix("www.") if parsed.scheme == "https" else ""


def _editor(site, fields):
    candidates = []
    for field in fields:
        name = fold(field["name"] + " " + field["aid"])
        if re.search(r"\b(password|email|phone|login|mat khau|tai khoan|otp|history|lich su)\b", name):
            continue
        if site in ("chatgpt","gemini","claude","copilot","perplexity","grok"):
            suitable = re.search(r"\b(prompt|chatgpt|gemini|ask|hoi|nhap cau lenh|nhap tin nhan|message|chat|nhap cau hoi|claude|copilot|grok)\b", name)
        else:
            suitable = re.search(r"\b(search|tim kiem|tim|searchinput|query|q|sb form q)\b", name)
        if suitable:
            candidates.append(field)
    return candidates[0] if len(candidates) == 1 else None


class VisualTask:
    def __init__(self, operation, task):
        self.op, self.task = operation, task
        self.chrome = None
        self.route = ""

    def log(self, message):
        self.op.ui.write_log("JARVIS · " + message)

    def wait(self, read, reason, seconds=10, *, recover=False):
        deadline = time.monotonic() + seconds
        while True:
            self.op.check()
            result = read()
            if result:
                return result
            if time.monotonic() >= deadline:
                raise (VisualRecovery if recover else DesktopError)(reason)
            time.sleep(.18)

    def inspect(self, kind, hwnd=None, **params):
        import win32gui as win
        from core.desktop_windows import _accessibility
        self.op.check()
        return _accessibility(dict(inspect=kind, hwnd=hwnd or win.GetForegroundWindow(), **params))

    def send(self, command, target, guard, point=None):
        from vendor.freefall.src.freefall.commands import Command, parse_line
        from vendor.freefall.src.freefall.act.mapping import Mapping
        op = self.op
        for _ in range(3):
            op.check()
            op.frame = frame = op.surface.observe(op.clock)
            line = command
            if point:
                pos = Mapping.for_frame(frame).to_shot(*point)
                if not pos:
                    raise DesktopError("mục cần bấm nằm ngoài màn hình đã chọn")
                line = f"{command} {pos[0]} {pos[1]}"
                if command == "scroll":
                    line += " 0 120"
            cmd = parse_line(line, width=frame.width, height=frame.height)
            if not isinstance(cmd, Command):
                raise DesktopError("không thể tạo thao tác")
            if asyncio.run(op.send_checked(cmd, target, guard)):
                self.log("Đã thao tác " + (command if cmd.verb != "type" else "gõ văn bản"))
                return
        raise DesktopError("giao diện thay đổi, chưa gửi thao tác")

    def type_text(self, text, target, guard):
        self.send("type " + json.dumps(text, ensure_ascii=False), target, guard)

    def click_item(self, kind, hwnd, name, item):
        point = item["x"], item["y"]
        def validate():
            current = self.inspect(kind, hwnd, name=name)
            if not current.get("exposed") or (current["x"], current["y"]) != point:
                raise DesktopError("vị trí mục đã thay đổi")
        self.send("double" if kind == "shortcut" else "click", name, validate, point)

    def window_action(self):
        import win32gui as win
        import win32process
        from core import appidentity, screenview
        app = self.task.app
        proc = APPS.get(fold(app), app.lower())
        candidates = [w for w in screenview.taskbar_windows()
                      if w["process"].lower().removesuffix(".exe").replace(" ", "") == proc.replace(" ", "")
                      or (w["process"].casefold() == "applicationframehost.exe"
                          and w["title"].casefold() == app.casefold())]
        if len(candidates) != 1:
            raise DesktopError("không xác định được duy nhất một cửa sổ " + app)
        selected = candidates[0]
        hwnd = selected["hwnd"]
        def same_window():
            return win.IsWindow(hwnd) and win32process.GetWindowThreadProcessId(hwnd)[1] == selected["pid"]
        def foreground():
            return same_window() and win.GetForegroundWindow() == hwnd and not win.IsIconic(hwnd)
        if self.task.action == "minimize" and win.IsIconic(hwnd):
            return "Verified already minimized: " + app
        if not foreground():
            self.op.check()
            if not same_window():
                raise DesktopError("cửa sổ đã thay đổi")
            self.log(f"{app} · khôi phục cửa sổ, thu nhỏ={bool(win.IsIconic(hwnd))}")
            appidentity.raise_hwnd(hwnd)
            self.wait(foreground, "không khôi phục được cửa sổ", 5)
        def button():
            if not foreground():
                raise DesktopError("cửa sổ mất tiêu điểm")
            return self.inspect(self.task.action, hwnd)
        target = self.wait(button, "không thấy nút trên thanh tiêu đề", 5, recover=True)
        def unchanged():
            if button() != target:
                raise DesktopError("nút trên thanh tiêu đề đã thay đổi")
        self.send("click", target["name"], unchanged, (target["x"], target["y"]))
        if self.task.action == "minimize":
            self.wait(lambda: same_window() and win.IsIconic(hwnd), "chưa thu nhỏ cửa sổ", 5)
            return "Verified minimized: " + app
        self.wait(lambda: not same_window(), "cửa sổ còn mở, kiểm tra yêu cầu lưu tài liệu", 6)
        return "Verified window closed: " + app

    def tab_action(self):
        import win32gui as win
        self.chrome = win.GetForegroundWindow()
        def tabs():
            self.require_chrome()
            return self.inspect("tabs", self.chrome)
        initial = tabs()
        if not initial:
            raise DesktopError("không đọc được thanh tab Chrome")
        if self.task.action == "new_tab":
            self.send("press ctrl+t", "New tab", self.require_chrome)
            self.wait(lambda: any(t["blank"] and t["selected"] for uid,t in tabs().items()
                                  if uid not in initial), "chưa xác minh được tab mới", 5)
            return "Verified new Chrome tab."
        # Only empty tabs. Never discard a page, a prompt or the last tab.
        closed = 0
        for uid, original in initial.items():
            self.op.check()
            if closed >= 5:
                break
            if not original["blank"]:
                continue
            current = tabs()
            tab = current.get(uid)
            if len(current) < 2 or not tab or not tab["blank"]:
                continue
            def same():
                latest = tabs()
                if len(latest)<2 or latest.get(uid) != tab:
                    raise DesktopError("thanh tab đã thay đổi")
            if not tab["selected"]:
                self.send("click", "New tab", same, (tab["x"], tab["y"]))
                tab = tabs().get(uid)
            if not tab or not tab["selected"] or "close_x" not in tab:
                continue
            def safe():
                same()
                state = self.inspect("page", self.chrome)
                addr = state.get("address") or {}
                if not tab["blank"] or addr.get("value") not in ("", "chrome://newtab/") or any(
                        not el["empty"] for el in state.get("fields", [])):
                    raise DesktopError("tab có nội dung, giữ nguyên")
            self.send("click", "Close empty tab", safe, (tab["close_x"],tab["close_y"]))
            def closed_only_this():
                after = tabs()
                return after and set(after) == set(current) - {uid}
            self.wait(closed_only_this, "chưa xác minh được tab đã đóng", 4)
            closed += 1
            self.log(f"Đã đóng tab trống · {len(current)} → {len(current)-1}")
        return f"Verified closed {closed} empty Chrome tabs. Other tabs preserved."

    def open_app(self):
        import win32gui as win
        from core import installed_apps
        app = self.task.app
        proc = APPS.get(fold(app), app.lower())
        def ready():
            foreground = _process()
            if foreground == "applicationframehost":
                import psutil
                import win32process
                names = set()
                def child(hwnd, _):
                    try:
                        pid = win32process.GetWindowThreadProcessId(hwnd)[1]
                        names.add(psutil.Process(pid).name().lower().removesuffix(".exe"))
                    except psutil.Error:
                        pass
                win.EnumChildWindows(win.GetForegroundWindow(), child, None)
                return proc in names
            return foreground.replace(" ", "") == proc.replace(" ", "")
        if ready():
            self.route = "đã ở phía trước"
            return
        shortcut = any(a.kind == "path" and a.name.casefold() == app.casefold() for a in installed_apps.catalog())
        items = _shortcut_list() if shortcut else None
        icon = self.inspect("shortcut", items, name=app) if items else None
        if icon:
            self.route = "shortcut Desktop"
            self.log(f"Mở {app} bằng {self.route}")
            if not icon["exposed"]:
                def still_covered():
                    if self.inspect("shortcut", items, name=app).get("exposed"):
                        raise DesktopError("Desktop vừa thay đổi")
                self.send("press win+d", "Show desktop", still_covered)
                def exposed():
                    item = self.inspect("shortcut", items, name=app)
                    return item if item.get("exposed") else None
                icon = self.wait(exposed, "shortcut bị che", 4, recover=True)
            self.click_item("shortcut", items, app, icon)
        else:
            self.route = "Start"
            self.log(f"Tìm {app} trong Start")
            def start_open():
                return _process() in ("startmenuexperiencehost", "searchhost", "searchapp")
            if not start_open():
                self.send("press ctrl+esc", "Start", self.op.check)
            self.wait(start_open, "Start chưa hiện", 5)
            def require_start():
                if not start_open():
                    raise DesktopError("mất tiêu điểm Start")
            if _process() in ("searchhost", "searchapp"):
                self.send("press ctrl+a", "Windows Start search", require_start)
            self.type_text(app, "Windows Start search", require_start)
            def result():
                require_start()
                hwnd = win.GetForegroundWindow()
                item = self.inspect("start", hwnd, name=app)
                return (hwnd, item) if item.get("exposed") else None
            hwnd, item = self.wait(result, "chưa thấy đúng ứng dụng trong Start", 8, recover=True)
            self.click_item("start", hwnd, app, item)
        self.wait(ready, f"chưa xác minh được cửa sổ {app}", 18)
        self.log(f"Đã xác minh cửa sổ {app}")

    def require_chrome(self):
        import win32gui as win
        if win.GetForegroundWindow() != self.chrome or _process() != "chrome":
            raise DesktopError("Chrome mất tiêu điểm")

    def address(self):
        self.require_chrome()
        return self.inspect("address", self.chrome).get("address") or {}

    def page(self, completed=False):
        self.require_chrome()
        expected = (self.task.previous + self.task.text) if completed else self.task.previous
        state = self.inspect("page", self.chrome, expected=expected)
        address = state.get("address") or {}
        if _domain(address.get("value")) != self.host:
            raise DesktopError("địa chỉ trang không khớp")
        return _editor(self.task.site, state.get("fields", []))

    def website(self):
        import win32gui as win
        self.chrome = win.GetForegroundWindow()
        self.host = _domain(SITES[self.task.site])
        url = "https://" + SITES[self.task.site] + "/"
        def empty_bar():
            bar = self.address()
            return bar.get("focused") and bar.get("value") == ""
        if not empty_bar() or not any(tab["selected"] and tab["blank"]
                                      for tab in self.inspect("tabs", self.chrome).values()):
            self.send("press ctrl+t", "New tab", self.require_chrome)
        self.wait(empty_bar, "thanh địa chỉ chưa sẵn sàng", 5)
        def require_empty():
            if not empty_bar():
                raise DesktopError("thanh địa chỉ không trống")
        self.type_text(url, "Browser address bar", require_empty)
        def exact_url():
            bar = self.address()
            if not bar.get("focused") or (bar.get("value") or "").rstrip("/") != url.rstrip("/"):
                raise DesktopError("Chrome chưa nhận đúng URL")
        self.send("press enter", "Navigate to requested site", exact_url)
        self.wait(lambda: _domain(self.address().get("value")) == self.host, "chưa thấy đúng trang", 12)
        if not self.task.text:
            self.wait(lambda: self.inspect("document", self.chrome, host=self.host),
                      "chưa xác minh được trang đã tải", 15)
            self.log(f"Đã xác minh trang {self.host}")
            return
        self.log(f"Đã tới địa chỉ {self.host}")
        previous = None
        def stable_field():
            nonlocal previous
            current = self.page()
            stable = current and current == previous and not current["aid"].startswith("pending-")
            previous = current
            return current if stable else None
        field = self.wait(stable_field, "không xác định được ô nhập phù hợp", 14, recover=True)
        def valid_field(item):
            return item and (item["matches"] if self.task.previous else item["empty"])
        if not valid_field(field):
            raise DesktopError("đã có nội dung trong ô nhập, giữ nguyên bản nháp")
        point = field["x"], field["y"]
        def editor(focused=False):
            current = self.page()
            if not valid_field(current):
                raise DesktopError("không còn thấy ô nhập trống")
            if (not focused and (current["x"], current["y"]) != point) or (
                    focused and (field["name"],field["aid"]) != (current["name"],current["aid"])):
                raise DesktopError("ô nhập đã thay đổi")
            if focused and not current["focused"]:
                raise DesktopError("ô nhập không có tiêu điểm")
        self.send("click", field["name"] or "Edit", editor, point)
        if self.task.previous:
            self.send("press ctrl+end", "End of draft", lambda: editor(True))
        self.type_text(self.task.text, "Editable field", lambda: editor(True))
        self.op.draft_typed = not self.task.search
        self.wait(lambda: (self.page(completed=True) or {}).get("matches"), "chưa đọc lại được đúng văn bản", 6)
        if not self.task.search:
            self.log(f"Đã đọc lại đúng văn bản tại {self.host}, chưa gửi")
            return
        def query_ready():
            current = self.page(completed=True)
            if not current or not current["matches"] or not current["focused"]:
                raise DesktopError("ô tìm kiếm đã thay đổi")
        self.send("press enter", "Search YouTube", query_ready)
        def results():
            address = self.address().get("value") or ""
            if _domain(address) != "youtube.com":
                return None
            url = urlsplit(address if "://" in address else "https://"+address)
            if url.path != "/results" or parse_qs(url.query).get("search_query") != [self.task.text]:
                return None
            entries = self.inspect("results", self.chrome)
            # Chrome updates the URL before the old home feed disappears.
            words = set(fold(self.task.text).split())
            return [v for v in entries if words <= set(fold(v["title"]).split())]
        videos = self.wait(results, "chưa xác minh được kết quả YouTube", 15)
        self.log("Đã tìm trên YouTube. Video hiển thị · " + " | ".join(v["title"] for v in videos[:2]))
        if self.task.play_back:
            self.play_and_back(videos, results)

    def play_and_back(self, videos, results):
        def guard_results():
            if not results():
                raise DesktopError("trang kết quả đã thay đổi")
        first = videos[0]
        self.send("scroll", "YouTube results", guard_results, (first["x"],first["y"]))
        def scrolled():
            current = results() or []
            if current and (current[0]["video"] != first["video"] or current[0]["y"] < first["y"]-16):
                return current
        changed = self.wait(scrolled, "chưa cuộn được trang", 5)
        words = set(fold(self.task.text).split())
        video = next((v for v in changed if words <= set(fold(v["title"]).split())), None)
        if not video:
            raise DesktopError("không có video khớp sau khi cuộn")
        def guard_video():
            if video not in (results() or []):
                raise DesktopError("vị trí video đã thay đổi")
        self.send("click", "YouTube video", guard_video, (video["x"], video["y"]))
        def on_video():
            value = self.address().get("value") or ""
            parsed = urlsplit(value if "://" in value else "https://"+value)
            return (_domain(value) == self.host and parsed.path == "/watch" and
                    parse_qs(parsed.query).get("v") == [video["video"]])
        self.wait(on_video, "chưa thấy đúng trang video")
        def position():
            if not on_video():
                raise DesktopError("đã chuyển sang trang khác")
            state = self.inspect("player", self.chrome)
            if "position" in state and not state.get("paused"):
                return state
            return None
        def guard_back():
            if not on_video():
                raise DesktopError("đã rời video")
        try:
            # Reveal the player controls without clicking an overlay or ad.
            import win32gui as win
            l, t, r, b = win.GetWindowRect(self.chrome)
            hover = (l + (r-l)//3, t + (b-t)*2//5)
            self.send("move", "Video controls", guard_back, hover)
            before = self.wait(position, "không thấy tiến trình phát", 30)
            self.send("move", "Video controls", guard_back, (hover[0]+24, hover[1]))
            def advanced():
                after = position()
                if (after and before["label"] == after["label"] and
                        after["position"] > before["position"]):
                    return after
            after = self.wait(advanced, "tiến trình phát không tăng", 12)
            self.log(f"Đã phát {video['title']} · {before['position']} → {after['position']}")
        finally:
            self.op.check()
            if on_video():
                self.send("press alt+left", "Back to results", guard_back)
                self.wait(results, "chưa trở lại kết quả tìm kiếm")
                self.log("Đã xác minh trở lại kết quả tìm kiếm")


def perform(op, task):
    routine = VisualTask(op, task)
    if task.action in ("close", "minimize"):
        return routine.window_action()
    if task.action == "trim":
        return routine.tab_action()
    routine.open_app()
    if task.action == "new_tab":
        return routine.tab_action()
    if task.site:
        routine.website()
    return (f"Verified {task.app} ({routine.route})" + (f" at {routine.host}" if task.site else "")
            + (", scrolled, played video and returned to search results." if task.play_back else
               ", video results verified, no playback." if task.search else
               ", exact draft verified, not submitted." if task.text else "."))
