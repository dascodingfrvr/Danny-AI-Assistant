"""Standalone chat window for Danny."""

from html import escape

import PySide6.QtWidgets
from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot

from app.ai.chat_service import ChatService


class AIWorker(QObject):
    """Run AI requests outside the UI thread."""

    finished = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        chat_service: ChatService,
        conversation_id: int,
        message: str,
    ) -> None:
        super().__init__()
        self.chat_service = chat_service
        self.conversation_id = conversation_id
        self.message = message

    @Slot()
    def run(self) -> None:
        import asyncio

        try:
            response = asyncio.run(
                self.chat_service.send_message(
                    self.conversation_id,
                    self.message,
                )
            )
            self.finished.emit(response)
        except Exception as exc:
            self.failed.emit(str(exc))


class ChatWindow(PySide6.QtWidgets.QMainWindow):
    """Danny's standalone conversational interface."""

    def __init__(self, chat_service: ChatService) -> None:
        super().__init__()

        self.setWindowTitle("Danny | Your personal assistant")
        self.resize(480, 650)
        self.setMinimumSize(380, 480)

        self.chat_service = chat_service
        self.chat_state = self.chat_service.load_or_create()
        self.worker_thread: QThread | None = None
        self.worker: AIWorker | None = None

        self._build_ui()
        if self.chat_state.messages:
            for message in self.chat_state.messages:
                sender = "You" if message.role == "user" else "Danny"
                background = "#F4E5D8" if message.role == "user" else "#FFF0D8"
                self._add_message(sender, message.content, background)
        else:
            self._add_message(
                "Danny",
                "Hello! I'm Danny. How can I help?",
                "#FFF0D8",
            )

    def _build_ui(self) -> None:
        central = PySide6.QtWidgets.QWidget()
        self.setCentralWidget(central)

        central.setStyleSheet("background-color: #FFF9F0;color: #493329;font-family: Segoe UI;")

        layout = PySide6.QtWidgets.QVBoxLayout(central)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        header = PySide6.QtWidgets.QLabel("🦆 Danny")
        header.setStyleSheet("font-size: 25px; font-weight: bold; color: #80543C;")
        layout.addWidget(header)

        subtitle = PySide6.QtWidgets.QLabel("Your offline AI companion")
        subtitle.setStyleSheet("color: #A58A77; font-size: 12px;")
        layout.addWidget(subtitle)

        self.memories_button = PySide6.QtWidgets.QPushButton("Memories")
        self.memories_button.clicked.connect(self.open_memories)
        layout.addWidget(self.memories_button)

        self.scroll = PySide6.QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(PySide6.QtWidgets.QScrollArea.Shape.NoFrame)

        self.message_container = PySide6.QtWidgets.QWidget()
        self.message_layout = PySide6.QtWidgets.QVBoxLayout(self.message_container)
        self.message_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.message_layout.setSpacing(12)

        self.scroll.setWidget(self.message_container)
        layout.addWidget(self.scroll, 1)

        input_layout = PySide6.QtWidgets.QHBoxLayout()
        input_layout.setSpacing(8)

        self.input = PySide6.QtWidgets.QLineEdit()
        self.input.setPlaceholderText("Talk to Danny...")
        self.input.setMinimumHeight(44)
        self.input.setStyleSheet(
            "QLineEdit {"
            "background: white;"
            "border: 1px solid #E8D7C7;"
            "border-radius: 14px;"
            "padding: 8px 12px;"
            "font-size: 14px;"
            "}"
        )
        self.input.returnPressed.connect(self.send_message)

        self.send_button = PySide6.QtWidgets.QPushButton("Send")
        self.send_button.setMinimumHeight(44)
        self.send_button.setStyleSheet(
            "QPushButton {"
            "background: #E9B95F;"
            "color: #493329;"
            "border: none;"
            "border-radius: 14px;"
            "padding: 8px 18px;"
            "font-weight: bold;"
            "}"
            "QPushButton:hover { background: #F0CA7E; }"
            "QPushButton:disabled { background: #D8C9B5; }"
        )
        self.send_button.clicked.connect(self.send_message)

        input_layout.addWidget(self.input, 1)
        input_layout.addWidget(self.send_button)
        layout.addLayout(input_layout)

    def _add_message(self, sender: str, message: str, background: str) -> None:
        bubble = PySide6.QtWidgets.QLabel(
            f"<b>{escape(sender)}</b><br>{escape(message).replace(chr(10), '<br>')}"
        )
        bubble.setWordWrap(True)
        bubble.setTextFormat(Qt.TextFormat.RichText)
        bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        bubble.setSizePolicy(
            PySide6.QtWidgets.QSizePolicy.Policy.Expanding,
            PySide6.QtWidgets.QSizePolicy.Policy.Minimum,
        )
        bubble.setStyleSheet(
            f"background: {background};border-radius: 14px;padding: 12px;font-size: 13px;"
        )

        self.message_layout.addWidget(bubble)

        self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())

    @Slot()
    def open_memories(self) -> None:
        dialog = MemoryDialog(self.chat_service, self)
        dialog.exec()

    @Slot()
    def send_message(self) -> None:
        message = self.input.text().strip()

        if not message or self.worker_thread is not None:
            return

        self.input.clear()
        self._add_message("You", message, "#F4E5D8")

        self.send_button.setEnabled(False)
        self.send_button.setText("Thinking...")
        self.input.setEnabled(False)

        self.worker_thread = QThread(self)
        self.worker = AIWorker(
            self.chat_service,
            self.chat_state.conversation_id,
            message,
        )
        self.worker.moveToThread(self.worker_thread)

        self.worker_thread.started.connect(self.worker.run)
        self.worker.finished.connect(self._on_response)
        self.worker.failed.connect(self._on_error)

        self.worker.finished.connect(self.worker_thread.quit)
        self.worker.failed.connect(self.worker_thread.quit)

        self.worker_thread.finished.connect(self._cleanup_worker)
        self.worker_thread.start()

    @Slot(str)
    def _on_response(self, response: str) -> None:
        self._add_message("Danny", response, "#FFF0D8")

    @Slot(str)
    def _on_error(self, error: str) -> None:
        self._add_message(
            "Danny",
            f"I couldn't connect to my AI brain. {error}",
            "#F8DFD8",
        )

    @Slot()
    def _cleanup_worker(self) -> None:
        if self.worker is not None:
            self.worker.deleteLater()

        if self.worker_thread is not None:
            self.worker_thread.deleteLater()

        self.worker = None
        self.worker_thread = None

        self.send_button.setEnabled(True)
        self.send_button.setText("Send")
        self.input.setEnabled(True)
        self.input.setFocus()


class MemoryDialog(PySide6.QtWidgets.QDialog):
    """View and delete Danny's saved memories."""

    def __init__(self, chat_service: ChatService, parent=None) -> None:
        super().__init__(parent)
        self.chat_service = chat_service
        self.setWindowTitle("Danny's memories")
        self.resize(430, 480)

        layout = PySide6.QtWidgets.QVBoxLayout(self)
        self.memory_list = PySide6.QtWidgets.QListWidget()
        self.memory_list.setWordWrap(True)
        layout.addWidget(self.memory_list)

        buttons = PySide6.QtWidgets.QHBoxLayout()
        refresh = PySide6.QtWidgets.QPushButton("Refresh")
        delete = PySide6.QtWidgets.QPushButton("Delete selected")
        buttons.addWidget(refresh)
        buttons.addWidget(delete)
        layout.addLayout(buttons)

        refresh.clicked.connect(self.refresh_memories)
        delete.clicked.connect(self.delete_selected)
        self.refresh_memories()

    def refresh_memories(self) -> None:
        self.memory_list.clear()
        for memory in self.chat_service.get_memories():
            item = PySide6.QtWidgets.QListWidgetItem(
                f"[{memory['category']}] {memory['content']}\n"
                f"Source: {memory['source']}"
            )
            item.setData(Qt.ItemDataRole.UserRole, memory["id"])
            self.memory_list.addItem(item)

        if self.memory_list.count() == 0:
            self.memory_list.addItem("Danny hasn't saved any memories yet.")

    def delete_selected(self) -> None:
        item = self.memory_list.currentItem()
        if item is None:
            return
        memory_id = item.data(Qt.ItemDataRole.UserRole)
        if memory_id is None:
            return
        answer = PySide6.QtWidgets.QMessageBox.question(
            self, "Delete memory", "Permanently delete this memory?"
        )
        if answer == PySide6.QtWidgets.QMessageBox.StandardButton.Yes:
            self.chat_service.delete_memory(memory_id)
            self.refresh_memories()
