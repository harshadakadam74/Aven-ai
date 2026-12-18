"""Windows dashboard and AI console for chat, voice, status and reminders."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from controllers.assistant_controller import AssistantController
from app.core import router
from ui.orb import OrbWidget
from ui.speech import SpeechOutput
from ui.speech_input import listen_and_transcribe, warm_model

STYLE = """
QWidget {
    color: #e8f2ff;
    font-family: 'Segoe UI';
    font-size: 13px;
}
QMainWindow, QWidget#appRoot { background: #070b14; }
QFrame#sidebar {
    background: #0a111f;
    border: 1px solid #19263b;
    border-radius: 20px;
}
QFrame#hero, QFrame#card, QFrame#composer {
    background: #0c1422;
    border: 1px solid #1b2b42;
    border-radius: 18px;
}
QFrame#hero { background: #0a1828; border-color: #174259; }
QFrame#divider { background: #1a2a3e; max-height: 1px; }
QLabel#brandMark {
    background: #0e3445;
    border: 1px solid #1e7184;
    border-radius: 12px;
    color: #67e8f9;
    font-size: 23px;
    font-weight: 700;
}
QLabel#brandName { color: #f0f9ff; font-size: 18px; font-weight: 700; }
QLabel#eyebrow { color: #56cde3; font-size: 10px; font-weight: 700; }
QLabel#pageTitle { color: #f3f8ff; font-size: 25px; font-weight: 650; }
QLabel#panelTitle { color: #e5efff; font-size: 14px; font-weight: 650; }
QLabel#muted, QLabel#status, QLabel#detail { color: #8494aa; }
QLabel#detail { font-size: 11px; }
QLabel#metric { color: #d7f8ff; font-size: 16px; font-weight: 650; }
QLabel#clock { color: #a9bdd1; font-size: 12px; }
QTextBrowser, QLineEdit {
    background: #080f1c;
    border: 1px solid #1d3048;
    border-radius: 13px;
    padding: 10px;
    selection-background-color: #0e7490;
}
QTextBrowser { padding: 14px; }
QPushButton {
    background: #122137;
    color: #c9d8e9;
    border: 1px solid #243b55;
    border-radius: 11px;
    padding: 10px 14px;
    font-weight: 600;
}
QPushButton:hover { background: #19304a; border-color: #28708a; color: #f0fbff; }
QPushButton:disabled { background: #111a29; color: #536278; border-color: #1b2737; }
QPushButton#primary {
    background: #17b9d1;
    color: #04121a;
    border: 0;
    padding: 12px 18px;
}
QPushButton#primary:hover { background: #5ce4f1; }
QPushButton#navButton {
    background: transparent;
    border: 1px solid transparent;
    color: #8fa0b6;
    text-align: left;
    padding: 11px 13px;
}
QPushButton#navButton:hover { background: #101f31; color: #dff8ff; }
QPushButton#navButton:checked {
    background: #102b3c;
    border-color: #18536a;
    color: #78e8f2;
}
QCheckBox { color: #9aabc0; spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; }
QSlider::groove:horizontal { height: 5px; background: #203047; border-radius: 2px; }
QSlider::handle:horizontal { width: 14px; margin: -5px 0; background: #45d5e5; border-radius: 7px; }
"""

log = logging.getLogger("aven.windows.ui")


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class _Worker(QRunnable):
    def __init__(self, fn) -> None:
        super().__init__()
        self._fn = fn
        self.signals = _Signals()

    @Slot()
    def run(self) -> None:
        try:
            self.signals.done.emit(self._fn())
        except Exception as exc:  # noqa: BLE001 - surface any failure in the UI
            log.error("Background operation failed (%s)", exc.__class__.__name__)
            self.signals.failed.emit(str(exc) or exc.__class__.__name__)


class MainWindow(QMainWindow):
    def __init__(self, controller: AssistantController) -> None:
        super().__init__()
        self._controller = controller
        self._pool = QThreadPool.globalInstance()
        self.setWindowTitle("Aven AI — Personal Assistant")
        self.setMinimumSize(1024, 700)
        self.resize(1320, 840)

        self._orb = OrbWidget()
        self._state_label = QLabel("Idle")
        self._state_label.setObjectName("status")
        self._state_label.setAlignment(Qt.AlignCenter)
        self._mode_label = QLabel(controller.mode_label)
        self._mode_label.setObjectName("status")
        self._mode_label.setWordWrap(True)
        self._input_language = controller.store.get_setting("voice.input_language", "auto")
        if self._input_language not in {"auto", "en", "hi", "mr"}:
            self._input_language = "auto"
        try:
            rate = self._setting_int("voice.rate", 175, 120, 240)
            volume = self._setting_int("voice.volume", 100, 0, 100) / 100
            self._speaker = SpeechOutput(
                voice_id=controller.store.get_setting("voice.output_id"),
                rate=rate,
                volume=volume,
            )
            self._voice_label = QLabel(self._voice_status())
        except Exception as exc:  # noqa: BLE001 - keep text chat available without speech
            self._speaker = None
            self._voice_label = QLabel(f"Spoken replies unavailable: {exc}")
        self._voice_label.setObjectName("status")
        self._listen_stop = None
        self._speech_ready = False
        self._last_transcript = ""
        self._last_transcript_at = 0.0
        self._voice_timings = None
        self._timed_voice_request = False
        self._speaking_started_at = None
        self._speech_requested_at = None
        if self._speaker is not None:
            self._speaker.on_started = self._on_speech_started
            self._speaker.on_finished = self._on_speech_finished

        self._transcript = QTextBrowser()
        self._transcript.setOpenExternalLinks(False)

        self._input = QLineEdit()
        self._input.setPlaceholderText("Type a message, e.g. “remind me to study at 7 pm”")
        self._input.returnPressed.connect(self._send)
        self._send_button = QPushButton("Send")
        self._send_button.clicked.connect(self._send)

        self._mic = QPushButton("Mic")
        self._mic.setText("Loading voice…")
        self._mic.setEnabled(False)
        self._mic.setToolTip("Start voice input in English, Hindi, or Marathi.")
        self._mic.clicked.connect(self._toggle_listening)
        self._stop_speaking = QPushButton("Stop speaking")
        self._stop_speaking.setEnabled(self._speaker is not None)
        self._stop_speaking.setToolTip("Stop Aven's spoken reply.")
        self._stop_speaking.clicked.connect(self._stop_voice)
        self._voice_settings = QPushButton("Voice settings")
        self._voice_settings.clicked.connect(self._open_voice_settings)
        self._diagnostics = QPushButton("Diagnostics")
        self._diagnostics.clicked.connect(self._show_diagnostics)

        self._private = QCheckBox("Private session (don't save this conversation)")
        clear = QPushButton("Clear history")
        clear.clicked.connect(self._clear_history)
        new_chat = QPushButton("New chat")
        new_chat.clicked.connect(self._new_chat)

        self._new_chat_button = new_chat
        self._clear_history_button = clear
        self._clock_label = QLabel()
        self._clock_label.setObjectName("clock")
        self._dashboard_provider_label = QLabel(controller.ai_status)
        self._dashboard_provider_label.setObjectName("metric")
        self._dashboard_provider_label.setWordWrap(True)
        self._update_clock()

        self._nav_buttons: dict[str, QPushButton] = {}
        self._pages = QStackedWidget()
        self._dashboard_page = self._build_dashboard()
        self._conversation_page = self._build_conversation()
        self._pages.addWidget(self._dashboard_page)
        self._pages.addWidget(self._conversation_page)

        root = QWidget()
        root.setObjectName("appRoot")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(14)
        layout.addWidget(self._build_sidebar())

        workspace = QVBoxLayout()
        workspace.setContentsMargins(8, 4, 8, 4)
        workspace.setSpacing(14)
        workspace.addLayout(self._build_topbar())
        workspace.addWidget(self._pages, 1)
        layout.addLayout(workspace, 1)

        self.setCentralWidget(root)
        self.setStyleSheet(STYLE)

        self._append("Aven", "Hi! Type a message to get started. Say “help” to see what I can do offline.")

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(30_000)

        self._reminder_timer = QTimer(self)
        self._reminder_timer.timeout.connect(self._check_reminders)
        self._reminder_timer.start(15_000)

        self._voice_label.setText("Loading offline speech model…")
        worker = _Worker(warm_model)
        worker.signals.done.connect(self._on_speech_ready)
        worker.signals.failed.connect(self._on_speech_unavailable)
        self._pool.start(worker)

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(224)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(10)

        brand = QHBoxLayout()
        mark = QLabel("A")
        mark.setObjectName("brandMark")
        mark.setAlignment(Qt.AlignCenter)
        mark.setFixedSize(44, 44)
        brand_text = QVBoxLayout()
        name = QLabel("AVEN AI")
        name.setObjectName("brandName")
        descriptor = QLabel("PERSONAL INTELLIGENCE")
        descriptor.setObjectName("eyebrow")
        brand_text.addWidget(name)
        brand_text.addWidget(descriptor)
        brand.addWidget(mark)
        brand.addLayout(brand_text, 1)
        layout.addLayout(brand)
        layout.addSpacing(26)

        section = QLabel("WORKSPACE")
        section.setObjectName("eyebrow")
        layout.addWidget(section)
        layout.addWidget(self._make_nav_button("01   Overview", "nav_overview", "overview"))
        layout.addWidget(self._make_nav_button("02   AI Console", "nav_chat", "conversation"))
        layout.addSpacing(18)

        tools_label = QLabel("TOOLS")
        tools_label.setObjectName("eyebrow")
        layout.addWidget(tools_label)
        voice = QPushButton("Voice settings")
        voice.setObjectName("navButton")
        voice.clicked.connect(self._open_voice_settings)
        layout.addWidget(voice)
        diagnostics = QPushButton("System diagnostics")
        diagnostics.setObjectName("navButton")
        diagnostics.clicked.connect(self._show_diagnostics)
        layout.addWidget(diagnostics)

        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        layout.addWidget(divider)
        provider_title = QLabel("AI PROVIDER")
        provider_title.setObjectName("eyebrow")
        layout.addWidget(provider_title)
        layout.addWidget(self._mode_label)
        layout.addStretch(1)

        local_label = QLabel("WINDOWS DESKTOP")
        local_label.setObjectName("eyebrow")
        layout.addWidget(local_label)
        local_detail = QLabel("Approved actions only")
        local_detail.setObjectName("detail")
        layout.addWidget(local_detail)
        return sidebar

    def _make_nav_button(self, text: str, name: str, page: str) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("navButton")
        button.setProperty("nav", True)
        button.setCheckable(True)
        button.clicked.connect(
            lambda _checked=False, target=page: self._navigate(target)
        )
        self._nav_buttons[name] = button
        if page == "overview":
            button.setChecked(True)
        return button

    def _build_topbar(self) -> QHBoxLayout:
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        eyebrow = QLabel("AVEN / WINDOWS INTERFACE")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Personal AI workspace")
        title.setObjectName("panelTitle")
        title_box.addWidget(eyebrow)
        title_box.addWidget(title)
        header.addLayout(title_box)
        header.addStretch(1)
        self._clock_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        header.addWidget(self._clock_label)
        return header

    def _build_dashboard(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(14)

        heading = QVBoxLayout()
        eyebrow = QLabel("CONTROL DECK   /   01")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Welcome to Aven")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Your voice-first workspace, ready when you are.")
        subtitle.setObjectName("muted")
        heading.addWidget(eyebrow)
        heading.addWidget(title)
        heading.addWidget(subtitle)
        layout.addLayout(heading)

        content = QHBoxLayout()
        content.setSpacing(14)
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        hero_layout.setSpacing(14)
        intro = QVBoxLayout()
        core_label = QLabel("AVEN CORE   /   READY")
        core_label.setObjectName("eyebrow")
        intro_title = QLabel("A smarter way\nto get things done.")
        intro_title.setStyleSheet("font-size: 23px; font-weight: 650; color: #f0f8ff;")
        intro_title.setWordWrap(True)
        intro_detail = QLabel(
            "Chat, speak, manage reminders, and use approved desktop actions."
        )
        intro_detail.setObjectName("muted")
        intro_detail.setWordWrap(True)
        state_caption = QLabel("ASSISTANT STATE")
        state_caption.setObjectName("eyebrow")
        self._state_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._state_label.setStyleSheet("font-size: 15px; color: #9cebf3; font-weight: 600;")
        open_console = QPushButton("Open AI console")
        open_console.setObjectName("primary")
        open_console.clicked.connect(
            lambda _checked=False: self._navigate("conversation")
        )
        intro.addWidget(core_label)
        intro.addSpacing(8)
        intro.addWidget(intro_title)
        intro.addWidget(intro_detail)
        intro.addSpacing(10)
        intro.addWidget(state_caption)
        intro.addWidget(self._state_label)
        intro.addStretch(1)
        intro.addWidget(open_console, 0, Qt.AlignLeft)
        hero_layout.addLayout(intro, 3)

        orb_column = QVBoxLayout()
        orb_column.addStretch(1)
        self._orb.setMinimumSize(230, 230)
        self._orb.setMaximumSize(300, 300)
        orb_column.addWidget(self._orb, 0, Qt.AlignCenter)
        orb_caption = QLabel("VOICE / TEXT / INTELLIGENCE")
        orb_caption.setObjectName("eyebrow")
        orb_caption.setAlignment(Qt.AlignCenter)
        orb_column.addWidget(orb_caption)
        orb_column.addStretch(1)
        hero_layout.addLayout(orb_column, 2)
        content.addWidget(hero, 2)

        quick = QFrame()
        quick.setObjectName("card")
        quick_layout = QVBoxLayout(quick)
        quick_layout.setContentsMargins(18, 18, 18, 18)
        quick_layout.setSpacing(10)
        quick_title = QLabel("QUICK ACCESS")
        quick_title.setObjectName("eyebrow")
        quick_layout.addWidget(quick_title)
        chat_button = QPushButton("Start a conversation")
        chat_button.clicked.connect(
            lambda _checked=False: self._navigate("conversation")
        )
        voice_button = QPushButton("Configure voice")
        voice_button.clicked.connect(self._open_voice_settings)
        diagnostics_button = QPushButton("Check system status")
        diagnostics_button.clicked.connect(self._show_diagnostics)
        quick_layout.addWidget(chat_button)
        quick_layout.addWidget(voice_button)
        quick_layout.addWidget(diagnostics_button)
        quick_layout.addStretch(1)
        trust = QLabel("Desktop actions remain allowlisted.")
        trust.setObjectName("detail")
        trust.setWordWrap(True)
        quick_layout.addWidget(trust)
        content.addWidget(quick, 1)
        layout.addLayout(content, 1)

        status_grid = QHBoxLayout()
        status_grid.setSpacing(12)
        status_grid.addWidget(
            self._make_status_card(
                "AI PROVIDER",
                self._dashboard_provider_label,
                "Configured from your private .env settings",
            )
        )
        status_grid.addWidget(
            self._make_status_card(
                "VOICE PIPELINE",
                self._voice_label,
                "Speech services load locally on this PC",
            )
        )
        language_value = QLabel("English  ·  हिंदी  ·  मराठी")
        language_value.setObjectName("metric")
        status_grid.addWidget(
            self._make_status_card(
                "LANGUAGES",
                language_value,
                "Voice recognition language can be selected in settings",
            )
        )
        layout.addLayout(status_grid)
        return page

    def _make_status_card(self, heading: str, value: QLabel, detail: str) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        card.setMinimumHeight(112)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 13, 16, 13)
        card_layout.setSpacing(5)
        title = QLabel(heading)
        title.setObjectName("eyebrow")
        value.setWordWrap(True)
        detail_label = QLabel(detail)
        detail_label.setObjectName("detail")
        detail_label.setWordWrap(True)
        card_layout.addWidget(title)
        card_layout.addWidget(value, 1)
        card_layout.addWidget(detail_label)
        return card

    def _build_conversation(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(12)

        heading = QHBoxLayout()
        title_box = QVBoxLayout()
        eyebrow = QLabel("CONVERSATION   /   HISTORY CONTROL")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("AI Console")
        title.setObjectName("pageTitle")
        title_box.addWidget(eyebrow)
        title_box.addWidget(title)
        heading.addLayout(title_box)
        heading.addStretch(1)
        self._new_chat_button.setObjectName("navButton")
        self._clear_history_button.setObjectName("navButton")
        heading.addWidget(self._new_chat_button)
        heading.addWidget(self._clear_history_button)
        layout.addLayout(heading)

        self._transcript.setObjectName("transcript")
        self._transcript.setOpenExternalLinks(False)
        layout.addWidget(self._transcript, 1)

        composer = QFrame()
        composer.setObjectName("composer")
        composer_layout = QVBoxLayout(composer)
        composer_layout.setContentsMargins(12, 10, 12, 10)
        composer_layout.setSpacing(8)
        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self._input.setPlaceholderText("Ask Aven anything…")
        self._send_button.setObjectName("primary")
        input_row.addWidget(self._input, 1)
        input_row.addWidget(self._send_button)
        composer_layout.addLayout(input_row)

        controls = QHBoxLayout()
        controls.addWidget(self._mic)
        controls.addWidget(self._stop_speaking)
        controls.addWidget(self._voice_settings)
        controls.addWidget(self._diagnostics)
        controls.addStretch(1)
        controls.addWidget(self._private)
        composer_layout.addLayout(controls)
        layout.addWidget(composer)
        return page

    def _navigate(self, page: str) -> None:
        if page == "conversation":
            self._pages.setCurrentWidget(self._conversation_page)
            self._nav_buttons["nav_chat"].setChecked(True)
            self._nav_buttons["nav_overview"].setChecked(False)
            self._input.setFocus()
            return
        self._pages.setCurrentWidget(self._dashboard_page)
        self._nav_buttons["nav_overview"].setChecked(True)
        self._nav_buttons["nav_chat"].setChecked(False)

    def _update_clock(self) -> None:
        self._clock_label.setText(datetime.now().strftime("%a, %d %b  ·  %I:%M %p"))

    # -- helpers ----------------------------------------------------------------

    def _set_state(self, state: str, label: str) -> None:
        self._orb.set_state(state)
        self._state_label.setText(label)

    def _setting_int(self, key: str, default: int, minimum: int, maximum: int) -> int:
        try:
            value = int(self._controller.store.get_setting(key, str(default)))
        except (TypeError, ValueError):
            return default
        return min(maximum, max(minimum, value))

    def _voice_status(self) -> str:
        if self._speaker is None:
            return "Spoken replies unavailable"
        return f"Spoken replies: {self._speaker.voice_gender} ({self._speaker.voice_name})"

    @Slot(object)
    def _on_speech_ready(self, _result) -> None:
        self._speech_ready = True
        self._mic.setText("Mic")
        self._mic.setEnabled(True)
        self._voice_label.setText(f"Speech ready | {self._voice_status()}")

    @Slot(str)
    def _on_speech_unavailable(self, message: str) -> None:
        self._mic.setText("Mic unavailable")
        self._mic.setEnabled(False)
        self._voice_label.setText(f"Speech input unavailable: {message}")

    def _append(self, who: str, text: str) -> None:
        safe = (
            text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>")
        )
        color = "#22d3ee" if who == "Aven" else "#a78bfa"
        self._transcript.append(f"<p><b style='color:{color}'>{who}</b><br>{safe}</p>")

    # -- actions ----------------------------------------------------------------

    def _send(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        self._append("You", text)
        if router.route(text).name == "stop":
            self._stop_voice()
        if not self._timed_voice_request:
            self._voice_timings = None
        self._timed_voice_request = False
        self._send_button.setEnabled(False)
        self._set_state("thinking", "Thinking…")
        private = self._private.isChecked()
        worker = _Worker(lambda: self._send_timed(text, private))
        worker.signals.done.connect(self._on_reply)
        worker.signals.failed.connect(self._on_error)
        self._pool.start(worker)

    def _send_timed(self, text: str, private: bool):
        started = time.perf_counter()
        reply = self._controller.send(text, private)
        return reply, time.perf_counter() - started

    def _toggle_listening(self) -> None:
        if not self._speech_ready:
            return
        if self._listen_stop is not None:
            self._listen_stop.set()
            self._mic.setText("Transcribing…")
            self._mic.setEnabled(False)
            return

        self._stop_voice()
        self._listen_stop = threading.Event()
        self._mic.setText("Stop listening")
        self._send_button.setEnabled(False)
        self._input.setEnabled(False)
        self._set_state("listening", "Listening…")
        worker = _Worker(lambda: listen_and_transcribe(self._listen_stop, self._input_language))
        worker.signals.done.connect(self._on_transcription)
        worker.signals.failed.connect(self._on_error)
        self._pool.start(worker)

    @Slot(object)
    def _on_transcription(self, result) -> None:
        text, language = result.text, result.language
        normalized = " ".join(text.casefold().split())
        now = time.monotonic()
        if normalized == self._last_transcript and now - self._last_transcript_at < 2.5:
            self._listen_stop = None
            self._mic.setText("Mic")
            self._mic.setEnabled(True)
            self._send_button.setEnabled(True)
            self._input.setEnabled(True)
            self._set_state("idle", "Duplicate transcription ignored")
            return
        self._last_transcript = normalized
        self._last_transcript_at = now
        self._voice_timings = {
            "listening": result.listening_seconds,
            "transcription": result.transcription_seconds,
        }
        self._timed_voice_request = True
        language_names = {"en": "English", "hi": "Hindi", "mr": "Marathi", "ur": "Hinglish"}
        self._listen_stop = None
        self._mic.setText("Mic")
        self._mic.setEnabled(True)
        self._voice_label.setText(
            f"Input: {language_names.get(language, language)} | {self._voice_status()}"
            if self._speaker is not None
            else f"Input: {language_names.get(language, language)}"
        )
        self._input.setEnabled(True)
        self._set_state("thinking", "Thinking…")
        self._input.setText(text)
        self._send()

    @Slot(object)
    def _on_reply(self, result) -> None:
        reply, processing_seconds = result
        self._append("Aven", reply.text)
        if reply.stop_speaking:
            self._stop_voice()
        elif self._speaker is not None:
            try:
                self._speech_requested_at = time.perf_counter()
                self._speaker.speak(reply.text)
            except Exception as exc:  # noqa: BLE001 - speech must not interrupt text chat
                self._voice_label.setText(f"Spoken replies unavailable: {exc}")
                self._stop_speaking.setEnabled(False)
        self._send_button.setEnabled(True)
        if self._speaker is None or reply.stop_speaking:
            self._set_state("idle", "Idle")
        else:
            self._set_state("speaking", "Speaking…")
        if self._voice_timings is not None:
            self._voice_timings["processing"] = processing_seconds
            self._voice_label.setText(
                f"Listening {self._voice_timings['listening']:.1f}s | "
                f"Transcription {self._voice_timings['transcription']:.1f}s | "
                f"Processing {processing_seconds:.1f}s"
            )
        self._input.setFocus()

    def _on_speech_started(self) -> None:
        self._speaking_started_at = time.perf_counter()
        if self._voice_timings is not None and self._speech_requested_at is not None:
            self._voice_timings["speech_start_latency"] = (
                self._speaking_started_at - self._speech_requested_at
            )
        self._set_state("speaking", "Speaking…")

    def _on_speech_finished(self) -> None:
        started = self._speaking_started_at
        self._speaking_started_at = None
        if started is not None:
            elapsed = time.perf_counter() - started
            if self._voice_timings is not None:
                self._voice_timings["speaking"] = elapsed
                self._voice_label.setText(
                    f"Listening {self._voice_timings['listening']:.1f}s | "
                    f"Transcription {self._voice_timings['transcription']:.1f}s | "
                    f"Processing {self._voice_timings['processing']:.1f}s | "
                    f"Speak start {self._voice_timings.get('speech_start_latency', 0):.1f}s | "
                    f"Speaking {elapsed:.1f}s"
                )
            self._set_state("idle", "Idle")

    def _stop_voice(self) -> None:
        if self._speaker is not None:
            self._speaker.stop()

    def _show_diagnostics(self) -> None:
        try:
            import sounddevice as sd

            device_index = sd.default.device[0]
            device = sd.query_devices(device_index) if device_index is not None and device_index >= 0 else None
            if device is None or device.get("max_input_channels", 0) < 1:
                microphone = "No default input device is available"
            else:
                microphone = f"Available: {device['name']}"
        except Exception as exc:  # noqa: BLE001 - diagnostic screen must remain available
            log.warning("Microphone diagnostic failed (%s)", exc.__class__.__name__)
            microphone = f"Unavailable ({exc.__class__.__name__})"

        speech_engine = (
            "faster-whisper tiny (ready)"
            if self._speech_ready
            else "faster-whisper tiny (loading or unavailable)"
        )
        voice_output = self._voice_status()
        actions = "\n".join(
            f"{name}: {description}"
            for name, description in self._controller.action_service.supported_actions.items()
        )
        dialog = QDialog(self)
        dialog.setWindowTitle("Aven diagnostics")
        dialog.resize(460, 420)
        content = QVBoxLayout(dialog)
        content.addWidget(QLabel(f"Microphone: {microphone}"))
        content.addWidget(QLabel(f"Speech recognition: {speech_engine}"))
        content.addWidget(QLabel(f"Speech output: {voice_output}"))
        content.addWidget(QLabel(f"AI provider: {self._controller.ai_status}"))
        content.addWidget(QLabel("Supported Windows actions:"))
        action_list = QLabel(actions)
        action_list.setTextInteractionFlags(Qt.TextSelectableByMouse)
        content.addWidget(action_list, 1)
        close = QPushButton("Close")
        close.clicked.connect(dialog.accept)
        content.addWidget(close)
        dialog.exec()

    def _open_voice_settings(self) -> None:
        original_voice = self._speaker.voice_id if self._speaker is not None else None
        original_rate = self._speaker.rate if self._speaker is not None else 175
        original_volume = round(self._speaker.volume * 100) if self._speaker is not None else 100
        dialog = QDialog(self)
        dialog.setWindowTitle("Voice settings")
        form = QFormLayout(dialog)

        voices = QComboBox()
        if self._speaker is not None:
            for voice_id, name, gender in self._speaker.voices:
                voices.addItem(f"{gender} - {name}", voice_id)
            voices.setCurrentIndex(max(0, voices.findData(self._speaker.voice_id)))
        else:
            voices.addItem("No installed speech voices")
            voices.setEnabled(False)
        form.addRow("Spoken voice", voices)

        languages = QComboBox()
        for label, code in (
            ("Automatic (English, Hindi, Marathi)", "auto"),
            ("English", "en"),
            ("Hindi", "hi"),
            ("Marathi", "mr"),
        ):
            languages.addItem(label, code)
        languages.setCurrentIndex(max(0, languages.findData(self._input_language)))
        form.addRow("Recognize speech as", languages)

        rate = QSlider(Qt.Horizontal)
        rate.setRange(120, 240)
        rate.setValue(self._speaker.rate if self._speaker is not None else 175)
        rate.setEnabled(self._speaker is not None)
        rate_label = QLabel(str(rate.value()))
        rate.valueChanged.connect(lambda value: rate_label.setText(str(value)))
        rate_row = QHBoxLayout()
        rate_row.addWidget(rate, 1)
        rate_row.addWidget(rate_label)
        form.addRow("Speech speed", rate_row)

        volume = QSlider(Qt.Horizontal)
        volume.setRange(0, 100)
        volume.setValue(round(self._speaker.volume * 100) if self._speaker is not None else 100)
        volume.setEnabled(self._speaker is not None)
        volume_label = QLabel(f"{volume.value()}%")
        volume.valueChanged.connect(lambda value: volume_label.setText(f"{value}%"))
        volume_row = QHBoxLayout()
        volume_row.addWidget(volume, 1)
        volume_row.addWidget(volume_label)
        form.addRow("Volume", volume_row)

        test_voice = QPushButton("Test voice")
        test_voice.setEnabled(self._speaker is not None)
        if self._speaker is not None:
            test_voice.clicked.connect(
                lambda: self._preview_voice(
                    voices.currentData(), rate.value(), volume.value() / 100
                )
            )
        form.addRow(test_voice)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._input_language = languages.currentData()
            self._controller.store.set_setting("voice.input_language", self._input_language)
            if self._speaker is not None:
                self._apply_voice_settings(voices.currentData(), rate.value(), volume.value())
        elif self._speaker is not None and original_voice is not None:
            self._apply_voice_settings(
                original_voice,
                original_rate,
                original_volume,
                persist=False,
            )

    def _preview_voice(self, voice_id: str, rate: int, volume: float) -> None:
        if self._speaker is None:
            return
        self._apply_voice_settings(voice_id, rate, round(volume * 100), persist=False)
        self._speaker.speak("Hello, I am Aven. नमस्कार, मी आवेन आहे.")

    def _apply_voice_settings(
        self,
        voice_id: str,
        rate: int,
        volume: int,
        persist: bool = True,
    ) -> None:
        if self._speaker is None:
            return
        self._speaker.set_voice(voice_id)
        self._speaker.set_rate(rate)
        self._speaker.set_volume(volume / 100)
        self._voice_label.setText(self._voice_status())
        if persist:
            self._controller.store.set_setting("voice.output_id", voice_id)
            self._controller.store.set_setting("voice.rate", str(rate))
            self._controller.store.set_setting("voice.volume", str(volume))

    @Slot(str)
    def _on_error(self, message: str) -> None:
        self._append("Aven", f"Something went wrong: {message}")
        self._listen_stop = None
        self._mic.setText("Mic")
        self._mic.setEnabled(True)
        self._send_button.setEnabled(True)
        self._input.setEnabled(True)
        self._set_state("error", "Error — you can try again")

    def _check_reminders(self) -> None:
        try:
            for reminder in self._controller.poll_due_reminders():
                self._append("Aven", f"⏰ Reminder: {reminder.title}")
                QApplication.beep()
        except Exception as exc:  # noqa: BLE001 - never crash the UI from a timer
            self._set_state("error", f"Reminder check failed: {exc}")

    def _new_chat(self) -> None:
        self._controller.new_conversation()
        self._transcript.clear()
        self._append("Aven", "Started a new conversation.")

    def _clear_history(self) -> None:
        answer = QMessageBox.question(
            self, "Clear history", "Delete all saved conversations? Notes, tasks and reminders are kept."
        )
        if answer != QMessageBox.Yes:
            return
        try:
            count = self._controller.clear_history()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Clear history", f"History could not be deleted: {exc}")
            return
        self._transcript.clear()
        self._append("Aven", f"Deleted {count} saved conversation(s).")

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        self._clock_timer.stop()
        self._reminder_timer.stop()
        if self._listen_stop is not None:
            self._listen_stop.set()
        self._pool.waitForDone(2000)
        if self._speaker is not None:
            self._speaker.close()
        self._controller.close()
        super().closeEvent(event)
