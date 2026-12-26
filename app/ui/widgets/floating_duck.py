"""Danny's window and behaviour: decides what she does, and where."""

import ctypes
import math
import random
import sys
from datetime import datetime

import keyboard

from PySide6.QtCore import (
    QElapsedTimer, QPoint, QPointF, QSettings, Qt, QTimer, Signal
)
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QInputDialog, QLabel, QMenu, QWidget

from app.ai.chat_service import ChatService
from app.ai.ollama_provider import OllamaProvider
from app.ai.voice_controller import VoiceController
from app.core.config import load_settings
from app.database.database import open_database
from app.ui.chat_window import ChatWindow

from .animations import Animator, State
from .art import DuckArt
from .schedule_store import ScheduleStore

# Window titles that count as slacking. Only read if you switch watching on.
DISTRACTIONS = ("youtube", "instagram", "netflix", "facebook", "reddit", "prime video", "steam")
CORNERS = {"Top left": (0, 0), "Top right": (1, 0), "Bottom left": (0, 1), "Bottom right": (1, 1)}


def system_status() -> tuple[str, float]:
    """(active window title, idle seconds). Windows only; nothing is stored or sent."""
    if sys.platform != "win32":
        return "", 0.0

    class LastInput(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]

    user32 = ctypes.windll.user32
    title = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(user32.GetForegroundWindow(), title, 512)
    info = LastInput(ctypes.sizeof(LastInput), 0)
    user32.GetLastInputInfo(ctypes.byref(info))
    idle = ((ctypes.windll.kernel32.GetTickCount() - info.time) & 0xFFFFFFFF) / 1000
    return title.value.lower(), idle


class FloatingDuck(DuckArt, QWidget):
    SCALE = 0.18
    _voice_toggle_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Danny")
        self.setFixedSize(int(1312 * self.SCALE), int(1199 * self.SCALE))
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self.store = ScheduleStore()
        self.chat_window: ChatWindow | None = None

        self.db_engine, self.session_factory = open_database(load_settings())
        self.chat_service = ChatService(
            session_factory=self.session_factory,
            provider=OllamaProvider(),
        )

        self._voice_controller: VoiceController | None = None
        self._voice_hotkey = None
        self._voice_toggle_requested.connect(self.toggle_voice_mode)
        try:
            self._voice_hotkey = keyboard.add_hotkey(
                "ctrl+7", self._voice_toggle_requested.emit
            )
            print("Danny voice hotkey registered: Ctrl+7")
        except Exception as exc:
            print(f"Could not register voice hotkey: {exc}")

        QApplication.instance().aboutToQuit.connect(self._shutdown_voice)
        QApplication.instance().aboutToQuit.connect(self.db_engine.dispose)
        self.settings = QSettings("Danny", "DannyAssistant")
        self.watching = self.settings.value("watching", False, bool)  # off until you allow it
        self.corner = self.settings.value("corner", "", str)
        self.locked = self.corner in CORNERS
        self.playtime = False

        self.animator = Animator()
        self.pose = self.animator.pose
        self.look = QPointF()
        self.state, self.t, self._until = State.IDLE, 0.0, 0.0
        self._walk_to = self._drag = None
        self._press = QPoint()
        self._clicks = []
        self._slack = 0
        self._next_watch, self._next_play, self._last_touch = 1.0, 0.0, 0.0
        self._reminder = ""

        self._bubble = QLabel(None, Qt.WindowType.ToolTip)
        self._bubble.setStyleSheet(
            "background:#FFF8EC; color:#3A1C12; border:2px solid #8B5A3C;"
            "padding:8px; font-size:14px;"
        )
        self._hide = QTimer(self, singleShot=True)
        self._hide.timeout.connect(self._bubble.hide)

        area = self._area()
        self.move(area.right() - self.width() - 20, self._floor())
        if self.locked:
            self._go_to_corner()
        self.clock = QElapsedTimer()
        self.clock.start()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    # ---------- actions for your assistant ----------
    def set_state(self, state: State, seconds: float = 3) -> None:
        self.state, self._until = state, self.t + seconds

    def listen(self) -> None:
        self.set_state(State.LISTENING, 3600)

    def think(self) -> None:
        self.set_state(State.THINKING, 3600)

    def speak(self, text: str) -> None:
        seconds = max(2, len(text) / 14)
        self.set_state(State.SPEAKING, seconds)
        self.say(text, seconds + 2)

    def say(self, text: str, seconds: float = 4) -> None:
        if self._reminder and text != self._reminder:
            return  # never cover an unread reminder
        self._bubble.setText(text)
        self._bubble.adjustSize()
        self._place_bubble()
        self._bubble.show()
        if seconds:
            self._hide.start(int(seconds * 1000))
        else:
            self._hide.stop()

    # ---------- position ----------
    def _area(self):
        return self.screen().availableGeometry()  # excludes the taskbar

    def _floor(self) -> int:
        return self._area().bottom() - self.height() + 1

    def _place_bubble(self) -> None:
        area, b = self._area(), self._bubble
        x = max(
            area.left(), min(self.x() + (self.width() - b.width()) // 2, area.right() - b.width())
        )
        y = self.y() - b.height()
        b.move(x, y if y >= area.top() else self.y() + self.height())

    def _go_to_corner(self) -> None:
        area, (right, bottom) = self._area(), CORNERS[self.corner]
        self.move(
            area.right() - self.width() + 1 if right else area.left(),
            self._floor() if bottom else area.top(),
        )

    def lock(self, corner: str) -> None:
        self.corner, self.locked, self.playtime, self._walk_to = corner, True, False, None
        self.settings.setValue("corner", corner)
        self._go_to_corner()
        self.set_state(State.UPSET, 5)
        self.say("Locked in a corner? Hmph... fine.")

    def unlock(self) -> None:
        self.corner, self.locked = "", False
        self.settings.setValue("corner", "")
        self.move(self.x(), self._floor())
        self.set_state(State.HAPPY, 2)

    def set_playtime(self, on: bool) -> None:
        self.playtime, self._walk_to, self._next_play = on, None, self.t + 1
        self.set_state(State.HAPPY, 2)
        if not on:
            self.move(self.x(), self._floor())

    def set_watching(self, on: bool) -> None:
        self.watching, self._slack = on, 0
        self.settings.setValue("watching", on)
        self.say("I'll check window titles, on this PC only." if on else "I've stopped watching.")

    # ---------- behaviour ----------
    def _tick(self) -> None:
        now = self.clock.elapsed() / 1000
        dt, self.t = min(now - self.t, 0.05), now
        if self.state is not State.IDLE and now > self._until:
            self.state = State.IDLE
        if now >= self._next_watch:
            self._next_watch = now + 1
            self._every_second()
        if self.playtime:
            self._play(dt)

        d = QCursor.pos() - self.geometry().center()
        target = QPointF(max(-1, min(1, d.x() / 400)), max(-1, min(1, d.y() / 400)))
        self.look += (target - self.look) * min(1, dt * 10)
        self.pose = self.animator.update(
            self.state, now, dt, self.look.x(), self._walk_to is not None
        )
        self.update()

    def _play(self, dt: float) -> None:
        if self._drag is not None:
            return
        if self._walk_to is None and self.t > self._next_play:
            self._next_play = self.t + random.uniform(4, 8)
            area = self._area()
            x = random.randint(area.left(), area.right() - self.width())
            action = random.choice(["walk", "walk", "phase", "happy"])
            if action == "walk":
                self._walk_to, self._walk_x = x, float(self.x())
            elif action == "phase":
                self.move(x, self._floor())
            else:
                self.set_state(State.HAPPY, 2)
        if self._walk_to is not None:
            gap = self._walk_to - self._walk_x
            self._walk_x += math.copysign(min(abs(gap), 80 * dt), gap)
            self.move(round(self._walk_x), self._floor())
            if abs(gap) <= 1:
                self._walk_to = None

    def _every_second(self) -> None:
        # Reminders come first, so nothing below can skip them
        now = datetime.now()
        messages = self.store.due(now)
        messages.extend(self.store.dated_due(now))
        if messages:
            self._reminder = "\n".join(filter(None, [self._reminder, *messages]))
            self.set_state(State.WAVE, 8)
            self.say(self._reminder, 0)  # stays until you click her
            QApplication.beep()
        if self.watching:
            title, idle = system_status()
            if idle > 180:
                self._slack = 0
                self._last_touch = self.t
                self.set_state(State.SLEEPY, 2)
                return
            if any(word in title for word in DISTRACTIONS):
                self._slack += 1
                if self._slack == 30:
                    self.set_state(State.UPSET, 8)
                    self.say("Um... weren't we going to work?")
                elif self._slack >= 120 and self._slack % 60 == 0:
                    self.set_state(State.ANGRY, 12)
                    self.say("HEY! Get back to work!")
            else:
                self._slack = max(0, self._slack - 3)
        if self.t - self._last_touch > 1200:
            self._last_touch = self.t
            self.set_state(State.UPSET, 8)
            self.say("You forgot about me...")

    # ---------- mouse and menu ----------
    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._last_touch, self._walk_to = self.t, None
        self._press = event.globalPosition().toPoint()
        if not self.locked:
            self._drag = self._press - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:
        if self._drag is not None:
            self.move(event.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        moved = (event.globalPosition().toPoint() - self._press).manhattanLength()
        dragged, self._drag = self._drag is not None, None
        if dragged and moved >= 5:
            self.move(self.x(), self._floor())  # she always lands by the taskbar
        elif self._reminder:
            self._reminder = ""
            self._bubble.hide()
            self.set_state(State.HAPPY, 2)
        elif self.locked:
            self.set_state(State.UPSET, 4)
            self.say("I can't move, you locked me...")
        else:
            self._clicks = [t for t in self._clicks if self.t - t < 3] + [self.t]
            angry = len(self._clicks) >= 4
            self.set_state(State.ANGRY if angry else State.HAPPY, 6 if angry else 1.5)
            if angry:
                self.say("Quit poking me!")

    def ask_for_event(self) -> None:
        text, ok = QInputDialog.getText(
            None, "Add to schedule", "Time and task, e.g. 18:30 Study DSA"
        )
        if ok:
            try:
                clock, title = text.strip().split(maxsplit=1)
                self.store.add(clock, title)
                self.say(f"Got it! {title} at {clock}.")
            except ValueError:
                self.say("Please write it like 18:30 Study DSA")

    def toggle_voice_mode(self) -> None:
        """Toggle continuous voice conversation on or off."""
        if self._voice_controller is not None:
            controller = self._voice_controller
            self._voice_controller = None
            controller.stop()
            self.set_state(State.IDLE, 2)
            self.say("Voice mode off.")
            return

        try:
            if self.chat_window is not None:
                conversation_id = self.chat_window.chat_state.conversation_id
            else:
                conversation_id = self.chat_service.load_or_create().conversation_id

            controller = VoiceController(
                chat_service=self.chat_service,
                conversation_id=conversation_id,
            )
            controller.status_changed.connect(self._on_voice_status)
            controller.response_received.connect(self.speak)
            controller.lipsync_started.connect(self.start_lipsync)
            controller.lipsync_finished.connect(self.stop_lipsync)
            controller.error_occurred.connect(self._on_voice_error)
            self._voice_controller = controller
            controller.start()
        except Exception as exc:
            self._voice_controller = None
            self._on_voice_error(str(exc))

    def _on_voice_status(self, status: str) -> None:
        """Reflect voice activity in Danny's animation state."""
        if status == "Listening...":
            self.listen()
        elif status == "Thinking...":
            self.think()
        elif status == "Speaking...":
            self.set_state(State.SPEAKING, 3600)
        elif status == "Voice mode stopped.":
            self.set_state(State.IDLE, 2)

    def _on_voice_error(self, error: str) -> None:
        """Show voice errors without interrupting the application."""
        self.set_state(State.UPSET, 6)
        self.say(f"Voice error: {error}", 8)

    def _shutdown_voice(self) -> None:
        """Release voice resources and unregister the global hotkey."""
        if self._voice_controller is not None:
            self._voice_controller.stop()
            self._voice_controller = None

        if self._voice_hotkey is not None:
            try:
                keyboard.remove_hotkey(self._voice_hotkey)
            except Exception as exc:
                print(f"Could not remove voice hotkey: {exc}")
            self._voice_hotkey = None

    def open_chat(self) -> None:
        """Open or bring Danny's chat window to the foreground."""
        if self.chat_window is None:
            self.chat_window = ChatWindow(self.chat_service)

        self.chat_window.show()
        self.chat_window.raise_()
        self.chat_window.activateWindow()

    def contextMenuEvent(self, event) -> None:
        self._last_touch = self.t
        menu = QMenu(self)
        menu.addAction("Talk to Danny", self.open_chat)
        menu.addSeparator()
        for text, on, slot in (
            ("Companion Mode", self.playtime, self.set_playtime),
            ("Focus Assistance (local only)", self.watching, self.set_watching),
        ):
            action = menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(on)
            action.setEnabled(not (self.locked and text == "Companion Mode"))
            action.toggled.connect(slot)
        corners = menu.addMenu("Pin Position")
        for name in CORNERS:
            corners.addAction(name, lambda checked=False, n=name: self.lock(n))
        if self.locked:
            menu.addAction("Unpin", self.unlock)
        menu.addSeparator()
        menu.addAction("Add to schedule", self.ask_for_event)
        remove = menu.addMenu("Remove from schedule")
        for event_id, clock, title in self.store.all():
            remove.addAction(
                f"{clock} {title}", lambda checked=False, i=event_id: self.store.delete(i)
            )
        menu.addAction("Say sorry", lambda: self.set_state(State.HAPPY, 2))
        menu.addAction("Exit Danny", QApplication.quit)
        menu.exec(event.globalPos())

