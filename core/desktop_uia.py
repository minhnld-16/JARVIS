"""Single Windows accessibility lookup or guarded Invoke. No agent or session."""
import json
import sys


def _control_states(info):
    """Return non-sensitive UI state flags (never field text values)."""
    el = info.element
    states = []
    try:
        if el.CurrentHasKeyboardFocus:
            states.append("focused")
    except Exception:
        pass
    role = info.control_type
    if role in {"TabItem", "ListItem", "RadioButton", "TreeItem"}:
        try:
            # UIA_SelectionItemIsSelectedPropertyId = 30079
            if el.GetCurrentPropertyValue(30079):
                states.append("selected")
        except Exception:
            pass
    if role in {"CheckBox", "ToggleButton", "Button", "RadioButton"}:
        try:
            # UIA_ToggleToggleStatePropertyId = 30128 (1=On, 2=Indeterminate)
            ts = el.GetCurrentPropertyValue(30128)
            if ts == 1:
                states.append("checked" if role == "CheckBox" else "on")
            elif ts == 2:
                states.append("mixed")
        except Exception:
            pass
    if role in {"Button", "MenuItem", "ComboBox", "SplitButton", "TreeItem"}:
        try:
            # UIA_ExpandCollapseExpandCollapseStatePropertyId = 30070 (1=Expanded, 0=Collapsed)
            es = el.GetCurrentPropertyValue(30070)
            if es == 1:
                states.append("expanded")
            elif es == 0:
                states.append("collapsed")
        except Exception:
            pass
    return states


def visible_controls(desktop, hwnd, budget_s=2.2):
    """Return prioritized on-screen hit points within a strict time budget.

    Uses breadth-first traversal so window chrome (tabs, toolbar, address bar)
    is always captured before deep document subtrees on huge web pages.
    Never reads field values or document text.
    """
    import time
    from collections import deque
    import win32gui
    if not hwnd or win32gui.GetForegroundWindow() != hwnd:
        return []
    win_l, win_t, win_r, win_b = win32gui.GetWindowRect(hwnd)
    root = desktop.window(handle=hwnd).wrapper_object()
    roles = {
        "Button", "Edit", "ListItem", "MenuItem", "Hyperlink", "TabItem",
        "ComboBox", "CheckBox", "RadioButton", "Slider", "SplitButton",
        "ToggleButton", "TreeItem",
    }
    prio_map = {
        "Edit": 0, "ComboBox": 0, "Slider": 0,
        "TabItem": 1, "Button": 1, "ToggleButton": 1, "SplitButton": 1,
        "MenuItem": 1, "RadioButton": 1, "CheckBox": 1,
        "ListItem": 2, "TreeItem": 2, "Hyperlink": 2,
    }
    candidates = []
    deadline = time.monotonic() + budget_s
    queue = deque([root])
    visited = 0
    while queue and visited < 1800 and time.monotonic() < deadline:
        node = queue.popleft()
        visited += 1
        try:
            children = node.children()
        except Exception:
            continue
        for child in children:
            if time.monotonic() >= deadline:
                break
            try:
                info = child.element_info
                role = info.control_type
                rect = info.rectangle
            except Exception:
                continue
            if rect.width() < 4 or rect.height() < 4:
                continue
            # Prune subtrees wholly outside the foreground window viewport.
            if rect.right <= win_l or rect.left >= win_r or rect.bottom <= win_t or rect.top >= win_b:
                continue
            if role in roles:
                try:
                    if not info.visible or not info.enabled:
                        continue
                    x, y = tuple(rect.mid_point())
                    if not (win_l <= x < win_r and win_t <= y < win_b):
                        continue
                    hit = win32gui.WindowFromPoint((x, y))
                    if not hit or win32gui.GetAncestor(hit, 2) != hwnd:
                        continue
                    if info.element.CurrentIsPassword:
                        continue
                    name = (info.name or "").strip()
                    if not name and role not in {"Edit", "Slider"}:
                        queue.append(child)
                        continue
                    states = _control_states(info)
                    prio = 0 if "focused" in states else prio_map.get(role, 2)
                    role_label = f"{role} ({', '.join(states)})" if states else role
                    candidates.append((prio, y, x, [role_label, name[:64], x, y]))
                    # Avoid descending into leaf controls that already represent one action.
                    if role in {"Edit", "ComboBox", "Slider", "Button", "Hyperlink", "MenuItem", "TabItem"}:
                        continue
                except Exception:
                    continue
            queue.append(child)
    # Keep focused items, inputs, sliders, tabs, buttons and menus ahead of long hyperlink lists.
    if len(candidates) > 80:
        candidates.sort(key=lambda c: (c[0], c[1], c[2]))
        candidates = candidates[:80]
    candidates.sort(key=lambda c: (c[1] // 24, c[2]))
    controls = [c[3] for c in candidates]
    return controls if win32gui.GetForegroundWindow() == hwnd else []


def inspect_desktop(desktop, data):
    """Read a named shortcut, Start result or editable control. Never invoke it."""
    import win32gui as win
    from pywinauto.uia_defines import IUIA
    kind = data["inspect"]
    hwnd = data["hwnd"]
    if not hwnd or not win.IsWindow(hwnd):
        return {}
    if kind != "shortcut" and win.GetForegroundWindow() != hwnd:
        return {}
    root = desktop.window(handle=hwnd).wrapper_object()
    if kind in ("close", "minimize"):
        names = {"close": {"close", "đóng"}, "minimize": {"minimize", "thu nhỏ"}}
        bounds = win.GetWindowRect(hwnd)
        candidates = []
        for button in root.descendants(control_type="Button"):
            info = button.element_info
            if not info.visible or not info.enabled or info.name.casefold() not in names[kind]:
                continue
            rect = info.rectangle
            x, y = tuple(rect.mid_point())
            if not (bounds[2] - 220 < x < bounds[2] and bounds[1] < y < bounds[1] + 70):
                continue
            hit = win.WindowFromPoint((x, y))
            if hit and win.GetAncestor(hit, 2) == hwnd:
                candidates.append(dict(x=x, y=y, name=info.name))
        return candidates[0] if len(candidates) == 1 else {}
    if kind == "tabs":
        tabs = {}
        for el in root.descendants(control_type="TabItem"):
            info = el.element_info
            uid = info.runtime_id
            if not uid or len(uid)<2 or uid[1] != hwnd or not info.visible:
                continue
            r = info.rectangle
            if r.width() < 25 or r.height() < 10:
                continue
            tab = dict(x=r.left + r.width()//3, y=(r.top+r.bottom)//2,
                       blank=info.name.casefold() in ("new tab", "thẻ mới"),
                       selected=bool(el.is_selected()))
            for button in el.children(control_type="Button"):
                if button.element_info.name.casefold() in ("close", "close tab", "đóng", "đóng thẻ"):
                    x,y = tuple(button.rectangle().mid_point())
                    hit = win.WindowFromPoint((x,y))
                    if hit and win.GetAncestor(hit, 2) == hwnd:
                        tab.update(close_x=x, close_y=y)
            tabs[str(tuple(uid))] = tab
        return tabs if win.GetForegroundWindow() == hwnd else {}
    if kind in ("shortcut", "start"):
        label = data["name"].casefold()
        items = (root.children(control_type="ListItem") if kind == "shortcut"
                 else root.descendants())
        for el in items:
            info = el.element_info
            if not info.visible or not info.enabled:
                continue
            title = info.name.strip().casefold()
            if kind == "start":
                # The preview also contains a non-clickable heading named after
                # the program. Only the actual Apps result is safe to launch.
                parts = [part.strip() for part in title.split(",")]
                if (info.control_type != "ListItem" or len(parts) < 2 or parts[0] != label
                        or parts[1] not in ("app", "desktop app", "ứng dụng", "ứng dụng máy tính")):
                    continue
            elif title not in (label, label+".lnk"):
                continue
            r = info.rectangle
            if r.width() <= 2 or r.height() <= 2:
                continue
            x, y = tuple(r.mid_point())
            # The icon, not the gap between icon and label.
            if kind == "shortcut":
                y = r.top + r.height() // 3
            hit = win.WindowFromPoint((x,y))
            shown = bool(hit and (hit == hwnd or win.GetAncestor(hit, 2) == hwnd))
            if shown or kind == "shortcut":
                return dict(x=x, y=y, exposed=shown)
        return {}

    def value_of(el):
        try:
            return el.iface_value.CurrentValue or ""
        except Exception:
            try:
                return el.iface_text.DocumentRange.GetText(2000) or ""
            except Exception:
                return None

    if kind == "document":
        from urllib.parse import urlsplit
        for page in root.descendants(control_type="Document"):
            info = page.element_info
            if not info.visible or not info.name:
                continue
            url = urlsplit(value_of(page) or "")
            if (url.scheme == "https" and (url.hostname or "").removeprefix("www.") == data["host"]
                    and page.children()):
                return True
        return False
    if kind == "player":
        import re
        tick = {}
        advertising = False
        for el in root.descendants(control_type="Button"):
            label = el.element_info.name.casefold()
            if label in ("play (k)", "phát (k)", "phát (phím tắt k)"):
                tick["paused"] = True
            if label in ("pause (k)", "tạm dừng (k)"):
                tick["paused"] = False
            if "bỏ qua quảng cáo" in label or "skip ad" in label:
                advertising = True
        if advertising:
            return {"advertising": True}
        for slider in root.descendants(control_type="Slider"):
            name = slider.element_info.name.lower()
            if not any(word in name for word in ("seek", "tiến trình", "tua", "progress", "thời gian", "thanh trượt tìm kiếm")):
                continue
            try:
                progress = float(slider.iface_range_value.CurrentValue)
            except Exception:
                continue
            tick.update(position=progress, label=name[:40])
            return tick
        return tick
    if kind == "results":
        from urllib.parse import urlsplit
        titles = []
        bounds = root.rectangle()
        for link in root.descendants(control_type="Hyperlink"):
            info = link.element_info
            if not info.visible or not info.name.strip():
                continue
            url = urlsplit(value_of(link) or "")
            if url.hostname not in ("youtube.com", "www.youtube.com") or url.path != "/watch":
                continue
            title = info.name.strip()[:150]
            if len(title) <= 8 or any(t["title"] == title for t in titles):
                continue
            rect = info.rectangle
            x, y = tuple(rect.mid_point())
            if not (bounds.top+100 < y < bounds.bottom-12 and bounds.left < x < bounds.right):
                continue
            hit = win.WindowFromPoint((x, y))
            if hit and win.GetAncestor(hit, 2) == hwnd:
                from urllib.parse import parse_qs
                video = parse_qs(url.query).get("v", [""])[0]
                if video:
                    titles.append(dict(title=title, video=video, x=x, y=y))
            if len(titles) >= 5:
                break
        return titles if win.GetForegroundWindow() == hwnd else []

    fields = []
    address = None
    editors = root.descendants(control_type="Edit")
    if kind == "page":
        editors.extend(root.descendants(control_type="ComboBox"))
    for el in editors:
        info = el.element_info
        if not info.visible or not info.enabled or info.element.CurrentIsPassword:
            continue
        rect = info.rectangle
        if rect.width() < 30 or rect.height() < 8:
            continue
        x, y = tuple(rect.mid_point())
        hit = win.WindowFromPoint((x,y))
        if not hit or win.GetAncestor(hit, 2) != hwnd:
            continue
        name = info.name.strip()
        addr = (info.automation_id == "view_1012" or name.casefold() in (
            "address and search bar", "thanh địa chỉ và tìm kiếm"))
        # Web content can name a field after browser chrome. Only trust
        # the browser's own toolbar outside the document.
        parent = el.parent()
        web = False
        for _ in range(32):
            if parent is None or parent.element_info.handle == hwnd and parent.element_info.control_type == "Window":
                break
            if parent.element_info.control_type == "Document":
                web = True
                break
            parent = parent.parent()
        if not web and not addr:
            continue
        value = value_of(el)
        focused = bool(info.element.CurrentHasKeyboardFocus)
        if not web:
            address = dict(focused=focused, value=value)
            if kind == "address":
                break
        else:
            fields.append(dict(name=name[:90], aid=info.automation_id[:65], x=x, y=y,
                               focused=focused, empty=value is not None and not value.strip(),
                               length=len(value) if value is not None else -1,
                               matches=bool(data.get("expected")) and value is not None
                               and value.strip() == data["expected"]))
    return dict(address=address, fields=fields) if win.GetForegroundWindow() == hwnd else {}


def query(data):
    import win32gui
    import win32process
    from pywinauto import Desktop
    from pywinauto.uia_defines import IUIA
    desktop = Desktop(backend="uia")
    if "inspect" in data:
        return {"target": inspect_desktop(desktop, data)}
    if "visible" in data:
        return {"target": visible_controls(desktop, data["visible"])}
    if data.get("focus"):
        focused = IUIA().iuia.GetFocusedElement()
        if not focused or focused.CurrentIsPassword:
            return {"error": "hãy tự nhập thông tin bí mật"}
        return {"target": str(focused.CurrentName or "")[:120]}
    x, y = data.get("x"), data.get("y")
    if "hwnd" not in data:
        hit = desktop.from_point(x, y)
        # Labels and decorative icons can be descendants of the actionable
        # element. Never cross a nested interactive control.
        node = hit
        for _ in range(4):
            if node.element_info.control_type not in {"Text", "Image", "Group", "Custom", "Pane"}:
                break
            parent = node.parent()
            if not parent or parent.element_info.control_type not in {
                    "Group", "Custom", "Pane", "Button", "ListItem", "MenuItem", "TabItem", "Hyperlink", "CheckBox"}:
                break
            if parent.element_info.control_type not in {"Group", "Custom", "Pane"}:
                hit = parent
                break
            node = parent
        if hit.element_info.element.CurrentIsPassword:
            return {"error": "hãy tự nhập thông tin bí mật"}
        return {"target": hit.element_info.name.strip()[:64]}
    h = data["hwnd"]
    def valid():
        return (win32gui.IsWindowVisible(h) and not win32gui.IsIconic(h)
                and win32gui.GetWindowText(h) == data["title"]
                and win32process.GetWindowThreadProcessId(h)[1] == data["pid"])
    if not valid():
        return {"error": "cửa sổ đã thay đổi"}
    root = desktop.window(handle=h).wrapper_object()
    buttons = []
    labels = []
    for button in root.descendants(control_type="Button"):
        r = button.rectangle()
        if data.get("list"):
            if r.width() and r.height() and button.is_enabled() and button.is_visible():
                name = button.window_text().strip()
                if name and len(name) <= 80:
                    labels.append([name, (r.left+r.right)//2, (r.top+r.bottom)//2])
            if len(labels) >= 60:
                break
            continue
        if r.left <= x < r.right and r.top <= y < r.bottom and button.is_enabled() and button.is_visible():
            buttons.append(button)
    if data.get("list"):
        return {"target": labels}
    if len(buttons) != 1 or not (target := buttons[0].window_text().strip()):
        return {"error": "không xác định được một nút duy nhất"}
    if "invoke" in data:
        if target != data["invoke"] or not valid():
            return {"error": "nút đã thay đổi"}
        # Pick a supported pattern before invoking. Never replay a failed action.
        if buttons[0].element_info.element.GetCurrentPropertyValue(30031):
            buttons[0].iface_invoke.Invoke()
        else:
            from pywinauto import uia_defines
            pattern = uia_defines.get_elem_interface(
                buttons[0].element_info.element, "LegacyIAccessible")
            pattern.DoDefaultAction()
    return {"target": target}


if __name__ == "__main__":
    print(json.dumps(query(json.load(sys.stdin))))
