import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import threading
import time
import unittest

from PyQt6.QtWidgets import QApplication, QMainWindow
from gui.window import MainWindow
from ui import JarvisUI


class ProbeWindow(MainWindow):
    def __init__(self):
        QMainWindow.__init__(self)
        self._tool_statuses = {}
        self.threads = []
        self._tool_status_sig.connect(self._set_tool_status)

    def _set_tool_status(self, name, text):
        self.threads.append(threading.get_ident())
        super()._set_tool_status(name, text)


class QtStatusTests(unittest.TestCase):
    def test_worker_only_emits_and_qt_thread_creates_statusbar(self):
        app = QApplication.instance() or QApplication([])
        window = ProbeWindow()
        ui = JarvisUI.__new__(JarvisUI)
        ui._win = window
        main_thread = threading.get_ident()
        thread = threading.Thread(target=lambda: ui.set_tool_status("plugin", "running [ESC]"))
        thread.start()
        thread.join(1)
        self.assertFalse(window.threads)
        app.processEvents()
        self.assertEqual(window.threads, [main_thread])
        self.assertIn("[ESC]", window.statusBar().currentMessage())
        ui.set_tool_status("other", "running")
        ui.set_tool_status("plugin", "")
        self.assertIn("other", window.statusBar().currentMessage())
        ui.set_tool_status("other", "")
        self.assertEqual(window.statusBar().currentMessage(), "")
        window.deleteLater()
        app.processEvents()


if __name__ == "__main__":
    unittest.main()
