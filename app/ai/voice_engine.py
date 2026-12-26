"""Local text-to-speech engine powered by Piper."""

import re
import threading
import tempfile
import wave
from collections.abc import Callable
from pathlib import Path

import numpy as np
import sounddevice as sd
from piper_tts.voice import PiperVoice


class VoiceEngine:
    """Generate and play Ducky's speech locally."""

    def __init__(
        self,
        model_path: str | Path,
        config_path: str | Path | None = None,
    ) -> None:
        self.voice = PiperVoice.load(
            model_path,
            config_path=config_path,
        )
        self.sample_rate = self.voice.config.sample_rate
        self._lock = threading.Lock()

    def speak(
        self,
        text: str,
        on_audio_start: Callable[[str], None] | None = None,
        on_audio_end: Callable[[], None] | None = None,
    ) -> None:
        """Synthesize, expose audio for lip-sync, and play speech."""
        sentences = [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\\s+", text.strip())
            if sentence.strip()
        ]
        if not sentences:
            return

        audio_parts: list[np.ndarray] = []
        for sentence in sentences:
            for chunk in self.voice.synthesize(sentence):
                audio_parts.append(chunk.audio_int16_array)
            audio_parts.append(
                np.zeros(int(self.sample_rate * 0.18), dtype=np.int16)
            )

        audio = np.concatenate(audio_parts)
        wav_path: Path | None = None

        try:
            with tempfile.NamedTemporaryFile(
                suffix=".wav", delete=False
            ) as temporary:
                wav_path = Path(temporary.name)

            with wave.open(str(wav_path), "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(self.sample_rate)
                wav_file.writeframes(audio.tobytes())

            if on_audio_start is not None:
                on_audio_start(str(wav_path))

            with self._lock:
                sd.play(audio, samplerate=self.sample_rate, blocking=True)

        finally:
            if on_audio_end is not None:
                on_audio_end()
            if wav_path is not None:
                wav_path.unlink(missing_ok=True)

    def stop(self) -> None:
        """Stop current playback."""
        sd.stop()