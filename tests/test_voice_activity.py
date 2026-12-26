import numpy as np

from app.ai.voice_activity import (
    VoiceActivityConfig,
    VoiceActivityDetector,
)


def test_detector_ignores_silence():
    detector = VoiceActivityDetector()

    silence = np.zeros(1600, dtype=np.float32)

    assert detector.process(silence) is None


def test_detector_captures_speech_with_pre_roll():
    config = VoiceActivityConfig(
        silence_duration=0.2,
        pre_roll_duration=0.3,
    )
    detector = VoiceActivityDetector(config)

    silence = np.zeros(1600, dtype=np.float32)
    speech = np.full(1600, 0.02, dtype=np.float32)

    detector.process(silence)
    detector.process(silence)

    detector.process(speech)

    for _ in range(2):
        result = detector.process(silence)

    assert result is not None
    assert len(result) >= 1600 * 3


def test_detector_resets_after_completed_utterance():
    config = VoiceActivityConfig(
        silence_duration=0.1,
        minimum_speech_duration=0.05,
    )
    detector = VoiceActivityDetector(config)

    speech = np.full(1600, 0.02, dtype=np.float32)
    silence = np.zeros(1600, dtype=np.float32)

    detector.process(speech)

    result = detector.process(silence)

    assert result is not None
    assert detector._speech_started is False
