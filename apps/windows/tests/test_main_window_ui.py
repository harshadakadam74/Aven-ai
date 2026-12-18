import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


class _Store:
    def get_setting(self, _key, default=None):
        return default

    def set_setting(self, _key, _value):
        pass


class _Speech:
    voices = [("voice-id", "Test voice", "Neutral")]
    voice_id = "voice-id"
    voice_name = "Test voice"
    voice_gender = "Neutral"
    rate = 175
    volume = 1.0
    on_started = None
    on_finished = None

    def speak(self, _text):
        pass

    def stop(self):
        pass

    def close(self):
        pass


class _Controller:
    store = _Store()
    mode_label = "Online AI: configured"
    ai_status = "Configured (test provider)"
    action_service = type("ActionService", (), {"supported_actions": {}})()

    def close(self):
        pass


class MainWindowUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    @patch("ui.main_window.warm_model", return_value=None)
    @patch("ui.main_window.SpeechOutput", return_value=_Speech())
    def test_sidebar_switches_between_overview_and_conversation(
        self, _speech, _warm_model
    ):
        window = MainWindow(_Controller())
        self.addCleanup(window.close)
        self.app.processEvents()

        self.assertIs(window._pages.currentWidget(), window._dashboard_page)
        window._nav_buttons["nav_chat"].click()
        self.assertIs(window._pages.currentWidget(), window._conversation_page)
        self.assertTrue(window._nav_buttons["nav_chat"].isChecked())
        self.assertFalse(window._nav_buttons["nav_overview"].isChecked())

        window._nav_buttons["nav_overview"].click()
        self.assertIs(window._pages.currentWidget(), window._dashboard_page)
        self.assertTrue(window._nav_buttons["nav_overview"].isChecked())


if __name__ == "__main__":
    unittest.main()
