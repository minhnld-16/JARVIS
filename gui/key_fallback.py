"""Settings box for the Gemini fallback keys."""
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QLabel,
                             QLineEdit, QScrollArea, QVBoxLayout, QWidget, QMessageBox)

from core import gemini
from memory.config_manager import get_gemini_keys, save_gemini_keys


class KeyFallbackDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Gemini API Fallback")
        self.resize(480, 560)
        self.setStyleSheet("QWidget{background:#06141c;color:#bfefff}"
                           "QLineEdit,QPushButton{border:1px solid #1d6f8a;padding:4px}")
        root = QVBoxLayout(self)
        note = QLabel("Used in order when the main key fails. Limits are per Google "
                      "project, so keys from one project share one quota.")
        note.setWordWrap(True)
        root.addWidget(note)
        body = QWidget()
        form = QFormLayout(body)
        saved = get_gemini_keys()[1:]
        self.boxes = []
        for i in range(gemini.MAX_FALLBACK_KEYS):
            box = QLineEdit(saved[i] if i < len(saved) else "")
            box.setEchoMode(QLineEdit.EchoMode.Password)
            form.addRow(f"Key {i + 1}", box)
            self.boxes.append(box)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        root.addWidget(scroll)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _save(self):
        keys = [b.text().strip() for b in self.boxes]
        try:
            current = get_gemini_keys()
            save_gemini_keys(current[:1] + [k for k in keys if k])
        except Exception as e:
            QMessageBox.warning(self, "Not saved", str(e))
            return
        self.accept()
