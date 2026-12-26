"""Detect speech segments from microphone audio."""

from collections import deque
from dataclasses import dataclass
from collections.abc import Callable

import numpy as np


@dataclass
class VoiceActivityConfig:
    """Voice activity detection settings."""

    sample_rate: int = 16000
    silence_duration: float = 1.2
    minimum_speech_duration: float = 0.35
    maximum_speech_duration: float = 20.0
    energy_threshold: float = 0.001
    pre_roll_duration: float = 0.3


class VoiceActivityDetector:
    """Collect speech audio and split it at periods of silence."""

    def __init__(self, config: VoiceActivityConfig | None = None) -> None:
        self.config = config or VoiceActivityConfig()
        self._pre_roll: deque[np.ndarray] = deque()
        self._pre_roll_samples = 0
        self.reset()

    def reset(self) -> None:
        self._chunks: list[np.ndarray] = []
        self._speech_started = False
        self._speech_samples = 0
        self._silence_samples = 0

    def process(
        self,
        audio: np.ndarray,
        on_speech_start: Callable[[], None] | None = None,
    ) -> np.ndarray | None:
        """Process an audio block and return a completed utterance."""
        audio = np.asarray(audio, dtype=np.float32).flatten()

        if audio.size == 0:
            return None

        energy = float(np.sqrt(np.mean(audio**2)))
        block_samples = len(audio)

        if not self._speech_started:
            self._pre_roll.append(audio.copy())
            self._pre_roll_samples += block_samples

            pre_roll_limit = int(
                self.config.pre_roll_duration * self.config.sample_rate
            )

            while (
                self._pre_roll
                and self._pre_roll_samples > pre_roll_limit
            ):
                removed = self._pre_roll.popleft()
                self._pre_roll_samples -= len(removed)

            if energy < self.config.energy_threshold:
                return None

            self._speech_started = True

            if on_speech_start is not None:
                on_speech_start()

            self._chunks = list(self._pre_roll)
            self._speech_samples = sum(map(len, self._chunks))
            self._silence_samples = 0
            self._pre_roll.clear()
            self._pre_roll_samples = 0

        else:
            self._chunks.append(audio.copy())
            self._speech_samples += block_samples

            if energy < self.config.energy_threshold:
                self._silence_samples += block_samples
            else:
                self._silence_samples = 0

        silence_limit = int(
            self.config.silence_duration * self.config.sample_rate
        )
        minimum_samples = int(
            self.config.minimum_speech_duration * self.config.sample_rate
        )
        maximum_samples = int(
            self.config.maximum_speech_duration * self.config.sample_rate
        )

        if (
            self._silence_samples >= silence_limit
            or self._speech_samples >= maximum_samples
        ):
            result = np.concatenate(self._chunks)
            valid = self._speech_samples >= minimum_samples
            self.reset()
            return result if valid else None

        return None
