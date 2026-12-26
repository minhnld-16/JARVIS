"""Transparent, click-through JARVIS guidance on the selected Windows display."""
import math
import time
from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QApplication, QWidget
from gui.style import mono_font
from gui.theme import C


class GuideInk(QWidget):
    def __init__(self, parent):
        flags = Qt.WindowType
        super().__init__(parent, flags.Tool | flags.FramelessWindowHint | flags.WindowStaysOnTopHint |
                         flags.WindowTransparentForInput | flags.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.items = []
        self.expiry = QTimer(self)
        self.expiry.timeout.connect(self.expire)
        self.painted = False

    def clear(self):
        self.items.clear()
        self.expiry.stop()
        self.hide()

    def expire(self):
        self.items = [i for i in self.items if i[0] > time.monotonic()]
        if self.items:
            self.update()
        else:
            self.clear()

    def apply(self, data):
        verb, a = data["verb"], data["args"]
        if verb == "clear":
            self.clear()
            return True
        screen = QApplication.primaryScreen()
        area = screen.geometry()
        ratio = screen.devicePixelRatio()
        if region := data.get("region"):
            x, y, w, h = region
            for candidate in QApplication.screens():
                g = candidate.geometry()
                d = candidate.devicePixelRatio()
                if g.x() <= x+w/2 < g.x()+g.width()*d and g.y() <= y+h/2 < g.y()+g.height()*d:
                    screen, ratio, area = candidate, d, g
                    break
            bounds = QRectF((x-area.x())/ratio, (y-area.y())/ratio, w/ratio, h/ratio)
        else:
            bounds = QRectF(0, 0, area.width(), area.height())
        self.setGeometry(area)
        sx, sy = bounds.width()/data["width"], bounds.height()/data["height"]
        def point(x, y):
            return QPointF(bounds.x()+x*sx, bounds.y()+y*sy)
        pos = point(a.get("x", 20), a.get("y", 20))
        rect = QRectF(pos.x(), pos.y(), a.get("w", 0)*sx, a.get("h", 0)*sy)
        if "id" in a:
            self.items = [i for i in self.items if i[2].get("id") != a["id"]]
        if verb == "erase":
            if "w" in a:
                self.items = [i for i in self.items if not (rect.intersects(i[3]) or rect.contains(i[3].center()))]
            self.expire()
            return True
        path = []
        if verb in ("line", "arrow"):
            path = [point(a["x1"], a["y1"]), point(a["x2"], a["y2"])]
        elif verb == "stroke":
            path = [point(*xy) for xy in a["pts"]]
        elif verb in ("pen", "marker"):
            path = [pos]
            for dx, dy in a["moves"]:
                path.append(path[-1]+QPointF(dx*sx, dy*sy))
        elif verb in ("circle", "point_at"):
            radius = a.get("r", 15)*(sx+sy)/2
            rect = QRectF(pos.x()-radius, pos.y()-radius, 2*radius, 2*radius)
        if path:
            rect = QPolygonF(path).boundingRect()
        end = float("inf") if a.get("keep") else time.monotonic()+12
        self.items.append((end, verb, a, rect, path))
        self.items = self.items[-64:]
        self.painted = False
        self.show()
        self.repaint()
        self.expiry.start(300)
        return self.isVisible() and self.painted

    def paintEvent(self, event):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setFont(mono_font(11))
            for _, verb, a, rect, path in self.items:
                color = QColor(a.get("color", C.PRI))
                if not color.isValid():
                    color = QColor(C.PRI)
                if verb == "marker":
                    color.setAlpha(100)
                p.setPen(QPen(color, a.get("width", 16 if verb == "marker" else 3)))
                if path:
                    p.drawPolyline(QPolygonF(path))
                    if verb == "arrow":
                        tip = path[-1]
                        angle = math.atan2(path[0].y()-tip.y(), path[0].x()-tip.x())
                        for delta in (-.5, .5):
                            p.drawLine(tip, tip + QPointF(18*math.cos(angle+delta), 18*math.sin(angle+delta)))
                elif verb in ("highlight", "box", "inspect"):
                    p.drawRoundedRect(rect, 5, 5)
                elif verb in ("circle", "ellipse", "point_at"):
                    p.drawEllipse(rect)
                text = a.get("text") or a.get("label") or ""
                if verb == "step":
                    text = str(a["n"]) + "  " + text
                if text:
                    flags = int(Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextWrapAnywhere)
                    card = p.boundingRect(QRectF(0, 0, min(500, self.width()-24), self.height()-30), flags, text)
                    card.moveTo(max(10, min(rect.x(), self.width()-card.width()-12)),
                                max(10, min(rect.bottom()+6, self.height()-card.height()-12)))
                    p.fillRect(card.adjusted(-6, -5, 6, 5), QColor(C.PANEL))
                    p.setPen(QColor(C.TEXT))
                    p.drawText(card, flags, text)
            self.painted = True
        finally:
            p.end()
