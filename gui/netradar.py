"""Network Radar: live scanner for devices connected to your local Wi-Fi / LAN."""
import math, platform, re, subprocess, threading, time

WIN = platform.system() == "Windows"

def _cmd(args):
    return subprocess.run(args, capture_output=True, text=True, errors="ignore", timeout=15,
                          creationflags=0x08000000 if WIN else 0)

def scan():
    """Read the local neighbour cache without contacting other devices."""
    result = _cmd(["arp", "-a"])
    if result.returncode:
        raise RuntimeError(result.stderr or "ARP cache unavailable")
    entries = {}
    for ip, mac in re.findall(r"(\d+\.\d+\.\d+\.\d+)\)?\s+(?:at\s+)?((?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2})", result.stdout, re.I):
        if not int(mac[:2], 16) & 1:
            entries[ip] = {"ip": ip, "name": ip, "mac": mac}
    return list(entries.values())

def make_window():
    from PyQt6.QtCore import Qt, QTimer, QPointF, QRectF
    from PyQt6.QtGui import QColor, QPainter, QPen, QConicalGradient, QLinearGradient, QFont
    from PyQt6.QtWidgets import QWidget
    try:
        from gui.theme import C
        from gui.style import load_fonts
        load_fonts(); pri, bg = C.PRI, C.BG
    except Exception:
        pri, bg = "#0a6cff", "#020611"

    class Radar(QWidget):
        def __init__(self):
            super().__init__(); self.setWindowTitle("Network Radar"); self.resize(1100, 660)
            self.offset = 0
            self.devices, self.status, self.busy = [], "", False
            self.loaded.connect(self.finish)
            self.timer = QTimer(self); self.timer.timeout.connect(self.update); self.timer.start(33)

        from PyQt6.QtCore import pyqtSignal
        loaded = pyqtSignal(list, str)

        def finish(self, devices, status):
            self.devices, self.status, self.busy = devices, status, False

        def rescan(self):
            if self.busy:
                return
            self.busy, self.status = True, "Reading local network cache..."
            def work():
                try:
                    found = scan()
                    self.loaded.emit(found, f"{len(found)} cached neighbours")
                except Exception as exc:
                    self.loaded.emit([], str(exc))
            threading.Thread(target=work, daemon=True).start()

        def wheelEvent(self, event):
            rows = max(1, (self.height() - 160) // 46)
            self.offset = max(0, min(len(self.devices) - rows, self.offset - event.angleDelta().y() // 120))
            self.update()

        def mousePressEvent(self, event):
            if event.button() == Qt.MouseButton.RightButton:
                from PyQt6.QtGui import QGuiApplication
                QGuiApplication.clipboard().setText("\n".join(d["ip"] + "\t" + d["mac"] for d in self.devices))
            else:
                self.offset = 0
                self.rescan()

        def paintEvent(self, _):
            p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
            c = QColor(pri); W, H = self.width(), self.height(); t = time.monotonic()
            def a(n, base=c):
                q = QColor(base); q.setAlpha(n); return q
            def font(px, bold=False):
                from gui.style import px_font
                f = px_font(px); f.setBold(bold); p.setFont(f)
            def glass(r):
                g = QLinearGradient(r.topLeft(), r.bottomRight()); g.setColorAt(0, a(70)); g.setColorAt(.25, QColor(255, 255, 255, 10)); g.setColorAt(1, a(30))
                p.setPen(QPen(QColor(255, 255, 255, 60), 1)); p.setBrush(g); p.drawRoundedRect(r, 24, 24)
            p.fillRect(self.rect(), QColor(bg))
            glass(QRectF(12, 12, W - 24, H - 24))
            p.setPen(QColor("white")); font(30, True); p.drawText(40, 62, "NETWORK RADAR")
            p.setPen(a(255, c.lighter(160))); font(14); p.drawText(40, 88, self.status + "   ·   click to refresh · right-click to copy")
            cx, cy, R = W * .29, H * .56, min(W * .23, H * .36)
            sweep = QConicalGradient(cx, cy, -t * 90 % 360); sweep.setColorAt(0, a(150)); sweep.setColorAt(.2, a(0)); sweep.setColorAt(1, a(0))
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(sweep); p.drawEllipse(QPointF(cx, cy), R, R)
            p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(a(130), 1.2))
            for k in (.33, .66, 1):
                p.drawEllipse(QPointF(cx, cy), R * k, R * k)
            p.drawLine(QPointF(cx - R, cy), QPointF(cx + R, cy)); p.drawLine(QPointF(cx, cy - R), QPointF(cx, cy + R))
            glass(QRectF(W * .56, 110, W * .41, H - 140))
            step = 46
            for i, d in enumerate(self.devices):
                ang = int(d["ip"].split(".")[-1]) / 255 * math.tau
                dist = R * (.25 + .7 * ((i * .618) % 1))
                pt = QPointF(cx + math.cos(ang) * dist, cy + math.sin(ang) * dist)
                p.setPen(Qt.PenStyle.NoPen); p.setBrush(a(70)); p.drawEllipse(pt, 12, 12); p.setBrush(QColor("white")); p.drawEllipse(pt, 4, 4)
                y = 130 + (i - self.offset) * step
                if 130 <= y < H - 45:
                    p.setPen(QColor("white")); font(14, True); p.drawText(QPointF(W * .58, y + 12), d["name"][:28])
                    p.setPen(a(255, c.lighter(170))); font(12)
                    p.drawText(QPointF(W * .58, y + 28), d["mac"])
    return Radar()

_win = None

def run(parameters: dict, player=None) -> str:
    from gui.ui_jobs import call
    close = parameters.get("action") == "close"
    def job():
        global _win
        if close:
            if _win:
                _win.hide()
            return
        _win = _win or make_window(); _win.show(); _win.raise_(); _win.rescan()
    try:
        call(player, job)
        return "Network Radar closed." if close else "Network Radar opened with the local network cache."
    except Exception as e:                                    # noqa: BLE001
        return f"Network Radar error: {e}"
