"""Continuous microphone capture and local speech recognition."""

import queue
import threading
from collections.abc import Callable

import numpy as np
import sounddevice as sd
from pywhispercpp.model import Model

from app.ai.voice_activity import VoiceActivityDetector


class VoiceListener:
    """Listen continuously and transcribe completed speech segments."""

    def __init__(self, model_name: str = "base") -> None:
        self.sample_rate = 16000
        self.block_size = 1600
        self.audio_queue: queue.Queue[np.ndarray] = queue.Queue()
        self.vad = VoiceActivityDetector()

        self.model = Model(
            model_name,
            initial_prompt=(
                "A natural conversation with a personal AI assistant. "
                "Topics include everyday life, reminders, scheduling, "
                "engineering, robotics, artificial intelligence, programming, "
                "electronics, mathematics and academics. "
                "Technical terms include PID control, SLAM, ROS, Python, C++, "
                "microcontrollers, sensors, kinematics and motion planning."
            ),
            temperature=0.0,
        )

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()

    def _clear_audio_queue(self) -> None:
        """Discard queued microphone audio."""
        while True:
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break

    def _audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: object,
        status: sd.CallbackFlags,
    ) -> None:
        """Queue microphone blocks without running inference in the callback."""
        if status:
            print("Audio status:", status)

        if not self._stop_event.is_set() and not self._pause_event.is_set():
            self.audio_queue.put(indata[:, 0].copy())

    def listen(
        self,
        on_transcript: Callable[[str], None] | None = None,
        on_speech_start: Callable[[], None] | None = None,
    ) -> None:
        """Listen until stopped and deliver completed speech segments."""
        self._stop_event.clear()
        self.vad.reset()
        self._clear_audio_queue()

        print("Danny is listening.")

        was_paused = False

        try:
            with sd.InputStream(
                samplerate=self.sample_rate,
                blocksize=self.block_size,
                channels=1,
                dtype="float32",
                callback=self._audio_callback,
            ):
                while not self._stop_event.is_set():

                    if self._pause_event.is_set():
                        if not was_paused:
                            self._clear_audio_queue()
                            self.vad.reset()
                            was_paused = True

                        self._stop_event.wait(0.05)
                        continue

                    if was_paused:
                        self._clear_audio_queue()
                        self.vad.reset()
                        was_paused = False

                    try:
                        audio = self.audio_queue.get(timeout=0.2)
                    except queue.Empty:
                        continue

                    utterance = self.vad.process(
                        audio,
                        on_speech_start=on_speech_start,
                    )

                    if utterance is None:
                        continue

                    print("\nRecognizing...")

                    segments = self.model.transcribe(
                        utterance,
                        n_processors=1,
                        language="en",
                    )

                    transcript = " ".join(
                        segment.text.strip()
                        for segment in segments
                    ).strip()

                    if transcript:
                        print("You:", transcript)

                        if on_transcript is not None:
                            on_transcript(transcript)
                    else:
                        print("No speech recognized.")

        except KeyboardInterrupt:
            print("\nStopping listener...")

    def pause(self) -> None:
        """Temporarily discard microphone audio."""
        self._pause_event.set()

    def resume(self) -> None:
        """Resume microphone audio capture."""
        self._pause_event.clear()

    def stop(self) -> None:
        """Request listener shutdown."""
        self._stop_event.set()
