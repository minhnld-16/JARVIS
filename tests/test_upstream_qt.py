import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import threading
import unittest
from PyQt6.QtWidgets import QApplication, QMainWindow
from gui.window import MainWindow
from gui.study_board import StudyBoard
from ui import JarvisUI


class StudyProbe(MainWindow):
    def __init__(self):
        QMainWindow.__init__(self)
        self._study_notes = ""
        self.threads = []
        self._study_sig.connect(self._apply_study)

    def _apply_study(self, kind, data):
        self.threads.append(threading.get_ident())
        super()._apply_study(kind, data)


class StudyQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_worker_delivers_study_and_notes_only_on_qt_thread(self):
        window = StudyProbe()
        ui = JarvisUI.__new__(JarvisUI)
        ui._win = window
        thread = threading.Thread(target=lambda: ui.study_solution("Integration", "First\n\nSecond"))
        thread.start()
        thread.join(1)
        self.assertFalse(window.threads)
        self.app.processEvents()
        self.assertEqual(window.threads, [threading.get_ident()])
        self.assertIn("First", window._study_board.content.toPlainText())
        self.assertNotIn("Second", window._study_board.content.toPlainText())
        window._study_board.notes.setPlainText("My notes")
        self.assertEqual(ui.get_notepad_text(), "My notes")
        window._study_dialog.close()
        window.close()

    def test_flashcards_hide_answer_then_reveal_and_advance(self):
        board = StudyBoard()
        board.receive({"op":"flashcards","title":"Cards","cards":[
            {"front":"First question","back":"Secret answer"},
            {"front":"Second question","back":"Second answer"}]})
        self.assertNotIn("Secret answer",board.content.toPlainText())
        board.reveal()
        self.assertIn("Secret answer",board.content.toPlainText())
        board.receive({"op":"next"})
        self.assertIn("Second question",board.content.toPlainText())
        self.assertNotIn("Second answer",board.content.toPlainText())
        board.close()

    def test_quiz_reveal_preserves_user_answer(self):
        board = StudyBoard()
        board.receive({"op":"quiz","questions":[{"question":"2+2?","options":["3","4"],"answer":"4"}]})
        board.answer.setText("4")
        events=[]
        board.answered.connect(events.append)
        board.reveal()
        self.assertEqual(events,[{"index":0,"given":"4"}])
        self.assertIn("Your answer: 4",board.content.toPlainText())
        board.close()
