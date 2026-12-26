"""Coordinate continuous voice conversations for Ducky."""

import asyncio
import queue
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from app.ai.chat_service import ChatService
from app.ai.voice_engine import VoiceEngine
from app.ai.voice_listener import VoiceListener
from app.core.config import project_root


class VoiceController(QObject):
    """Run microphone, AI conversation, and speech output in background threads."""

    status_changed = Signal(str)
    transcript_received = Signal(str)
    response_received = Signal(str)
    error_occurred = Signal(str)
    lipsync_started = Signal(str)
    lipsync_finished = Signal()

    def __init__(
        self,
        chat_service: ChatService,
        conversation_id: int,
    ) -> None:
        super().__init__()

        self.chat_service = chat_service
        self.conversation_id = conversation_id

        self._stop_event = threading.Event()
        self._speaking_event = threading.Event()
        self._transcripts: queue.Queue[str | None] = queue.Queue()

        self._listener: VoiceListener | None = None
        self._engine: VoiceEngine | None = None

        self._listener_thread: threading.Thread | None = None
        self._processor_thread: threading.Thread | None = None

    def start(self) -> None:
        """Start continuous listening and response processing."""
        if (
            self._listener_thread is not None
            and self._listener_thread.is_alive()
        ):
            return

        self._stop_event.clear()
        self._speaking_event.clear()

        self.status_changed.emit("Starting voice mode...")

        self._listener_thread = threading.Thread(
            target=self._listen_loop,
            name="DuckyVoiceListener",
            daemon=True,
        )

        self._processor_thread = threading.Thread(
            target=self._process_loop,
            name="DuckyVoiceProcessor",
            daemon=True,
        )

        self._listener_thread.start()
        self._processor_thread.start()

    def _on_speech_start(self) -> None:
        """Interrupt speech output when new microphone speech begins."""
        if not self._speaking_event.is_set():
            return

        engine = self._engine

        if engine is not None:
            print("Danny: Speech interruption detected.")
            self.status_changed.emit("Interrupted — listening...")
            engine.stop()

    def _listen_loop(self) -> None:
        """Capture and transcribe speech in the background."""
        try:
            listener = VoiceListener(model_name="base")
            self._listener = listener

            if self._stop_event.is_set():
                return

            self.status_changed.emit("Listening...")

            listener.listen(
                on_transcript=self._transcripts.put,
                on_speech_start=self._on_speech_start,
            )

        except Exception as exc:
            if not self._stop_event.is_set():
                self.error_occurred.emit(
                    f"Microphone or speech recognition error: {exc}"
                )
                self._stop_event.set()
                self._transcripts.put(None)

    def _process_loop(self) -> None:
        """Process transcripts and allow interruption during speech."""
        try:
            root = project_root()
            model_path = root / "en_US-ryan-medium.onnx"
            config_path = root / "en_US-ryan-medium.onnx.json"

            if not model_path.is_file():
                raise FileNotFoundError(
                    f"Piper voice model not found: {model_path}"
                )

            if not config_path.is_file():
                raise FileNotFoundError(
                    f"Piper voice configuration not found: {config_path}"
                )

            engine = VoiceEngine(model_path, config_path)
            self._engine = engine

            while not self._stop_event.is_set():
                try:
                    transcript = self._transcripts.get(timeout=0.2)
                except queue.Empty:
                    continue

                if transcript is None:
                    break

                listener = self._listener

                if listener is not None:
                    listener.pause()

                self.transcript_received.emit(transcript)
                self.status_changed.emit("Thinking...")

                try:
                    response = asyncio.run(
                        self.chat_service.send_message(
                            self.conversation_id,
                            transcript,
                        )
                    )

                    if self._stop_event.is_set():
                        break

                    self.response_received.emit(response)

                    if listener is not None:
                        listener.resume()

                    self.status_changed.emit("Speaking...")
                    self._speaking_event.set()

                    try:
                        engine.speak(
                            response,
                            on_audio_start=self.lipsync_started.emit,
                            on_audio_end=self.lipsync_finished.emit,
                        )
                    finally:
                        self._speaking_event.clear()

                except Exception as exc:
                    self.error_occurred.emit(
                        f"Conversation error: {exc}"
                    )

                finally:
                    self._speaking_event.clear()

                    if not self._stop_event.is_set():
                        if listener is not None:
                            listener.resume()

                        self.status_changed.emit("Listening...")

        except Exception as exc:
            if not self._stop_event.is_set():
                self.error_occurred.emit(
                    f"Voice output initialization error: {exc}"
                )
                self._stop_event.set()

                if self._listener is not None:
                    self._listener.stop()

        finally:
            self._speaking_event.clear()
            self.status_changed.emit("Voice mode stopped.")

    def stop(self) -> None:
        """Stop microphone capture and current speech playback."""
        if self._stop_event.is_set():
            return

        self._stop_event.set()
        self._speaking_event.clear()

        if self._listener is not None:
            self._listener.stop()

        if self._engine is not None:
            self._engine.stop()

        self._transcripts.put(None)
        self.status_changed.emit("Stopping voice mode...")
