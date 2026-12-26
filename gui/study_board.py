"""Native Study Station. Uses existing Qt dependencies, including offline use."""
import json
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTextBrowser,
                             QTextEdit, QPushButton, QLabel, QLineEdit)
from gui.theme import C
from gui.style import hud_font
from PyQt6.QtGui import QShortcut, QKeySequence
from PyQt6.QtCore import Qt


class StudyBoard(QWidget):
    notes_changed = pyqtSignal(str)
    answered = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._message = {}
        self._views = {}
        self._index = 0
        self._revealed = False
        self._answers = {}
        self.setFont(hud_font(11))
        self.setStyleSheet(f"background:{C.BG}; color:{C.TEXT};")
        layout = QVBoxLayout(self)
        self.title = QLabel("Study Station")
        layout.addWidget(self.title)
        self.content = QTextBrowser()
        layout.addWidget(self.content, 3)
        self._shortcuts = []
        for key, callback in (("Space", self.reveal), ("Right", lambda: self.receive({"op":"next"})),
                              ("Left", lambda: self.receive({"op":"prev"}))):
            shortcut = QShortcut(QKeySequence(key), self.content)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(callback)
            self._shortcuts.append(shortcut)
        self.answer = QLineEdit()
        self.answer.setPlaceholderText("Your answer")
        layout.addWidget(self.answer)
        row = QHBoxLayout()
        for label, callback in (("Previous", lambda: self.receive({"op":"prev"})),
                                ("Next", lambda: self.receive({"op":"next"})),
                                ("Reveal / Check", self.reveal)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
        layout.addLayout(row)
        layout.addWidget(QLabel("Notepad (saved for this session)"))
        self.notes = QTextEdit()
        self.notes.setPlaceholderText("Write your study notes here…")
        self.notes.textChanged.connect(lambda: self.notes_changed.emit(self.notes.toPlainText()))
        layout.addWidget(self.notes, 1)

    def receive(self, message):
        op = message.get("op", "status")
        if op in ("next", "prev"):
            self._index = max(0, self._index + (1 if op == "next" else -1))
            self._revealed = False
            self.answer.clear()
        elif op == "clear":
            self._message = {}
            self._views.clear()
            self._answers.clear()
        elif op == "restore":
            self._message = self._views.get(message.get("target"), self._message)
        elif op == "status":
            self.title.setText(str(message.get("text", "")))
            return
        else:
            self._message = message
            self._views[op] = message
            self._index = 0
            self._revealed = False
            self._answers.clear()
        self.render()

    def _items(self):
        return self._message.get("questions") or self._message.get("cards") or []

    def render(self):
        message = self._message
        op = message.get("op")
        self.title.setText(str(message.get("title") or "Study Station"))
        self.answer.setVisible(op == "quiz")
        items = self._items()
        if items:
            self._index = min(self._index, len(items) - 1)
            item = items[self._index]
            if not isinstance(item, dict):
                item = {"front": str(item)}
            question = item.get("question") or item.get("front") or item.get("term") or ""
            options = item.get("options") or []
            if isinstance(options, dict):
                options = [f"{key}. {value}" for key, value in options.items()]
            choices = "\n".join(f"{i+1}. {value}" for i, value in enumerate(options))
            text = f"### {self._index+1}/{len(items)}\n{question}\n\n{choices}"
            if self._revealed:
                correct = item.get("answer", item.get("back", item.get("definition", "")))
                text += f"\n\n**Answer:** {correct}\n\n{item.get('explanation') or item.get('note') or ''}"
                if op == "quiz":
                    text += f"\n\nYour answer: {self._answers.get(self._index, '')}"
            self.content.setMarkdown(text)
        elif op == "mindmap":
            self.content.setPlainText(self._tree(message.get("tree", {})))
        elif op == "render":
            markdown = str(message.get("markdown") or "")
            if message.get("reveal") == "all":
                self.content.setMarkdown(markdown)
            else:
                steps = markdown.split("\n\n")
                self._index = min(self._index, max(0, len(steps)-1))
                self.content.setMarkdown("\n\n".join(steps[:self._index+1]))
        else:
            self.content.clear()

    def _tree(self, node, depth=0):
        if isinstance(node, dict):
            title = node.get("label") or node.get("title") or node.get("name") or node.get("topic") or ""
            children = node.get("children") or node.get("branches") or []
            if not title and not children:
                return json.dumps(node, ensure_ascii=False, indent=2)
            return "  "*depth + str(title) + "\n" + "".join(self._tree(n, depth+1) for n in children)
        if isinstance(node, list):
            return "".join(self._tree(n, depth) for n in node)
        return "  "*depth + str(node) + "\n"

    def reveal(self):
        if self._message.get("op") == "quiz":
            self._answers[self._index] = self.answer.text()
            self.answered.emit({"index":self._index, "given":self.answer.text()})
        self._revealed = True
        if self._message.get("op") == "render":
            self._message["reveal"] = "all"
        self.render()
