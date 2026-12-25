"""How each state looks. No decisions are made here."""

import math
import random
from dataclasses import dataclass
from enum import Enum

State = Enum("State", "IDLE WAVE HAPPY SURPRISED SLEEPY LISTENING THINKING SPEAKING UPSET ANGRY")


@dataclass
class Pose:
    mouth: float = 0.35
    wave: float = 0.0
    hop: float = 0.0
    shake: float = 0.0
    tilt: float = 0.0
    breathe: float = 0.0
    eyes: str = "open"  # open, closed or smile
    eye_scale: float = 1.0
    brows: int = 0  # 1 angry, -1 upset
    mark: str = ""  # sleep, think or listen
    walking: bool = False


class Animator:
    MOUTH = {
        State.HAPPY: 1.0,
        State.SURPRISED: 0.8,
        State.WAVE: 0.9,
        State.SLEEPY: 0.0,
        State.UPSET: 0.0,
        State.ANGRY: 0.0,
        State.LISTENING: 0.1,
        State.THINKING: 0.0,
    }

    def __init__(self) -> None:
        self.pose = Pose()
        self._blink_at = 2.0

    def update(self, state: State, t: float, dt: float, look_x: float, walking: bool) -> Pose:
        p = self.pose
        mouth = self.MOUTH.get(state, 0.35)
        if state is State.SPEAKING:
            mouth = abs(math.sin(t * 13))
        p.mouth += (mouth - p.mouth) * min(1, dt * 20)
        p.wave += ((state is State.WAVE) - p.wave) * min(1, dt * 10)
        p.hop = -abs(math.sin(t * 7)) * 18 if state is State.HAPPY else 0
        p.shake = math.sin(t * 45) * 5 if state is State.ANGRY else 0
        p.breathe = math.sin(t * (1.3 if state is State.SLEEPY else 2.5)) * 3
        fixed = {State.SLEEPY: 12, State.LISTENING: -9, State.THINKING: 8}
        p.tilt = fixed.get(state, math.sin(t * 1.4) * 2 + look_x * 4)
        if t > self._blink_at + 0.15:
            self._blink_at = t + random.uniform(2, 5)
        p.eyes = (
            "smile"
            if state is State.HAPPY
            else "closed"
            if state is State.SLEEPY or t >= self._blink_at
            else "open"
        )
        p.eye_scale = 1.1 if state in (State.SURPRISED, State.LISTENING) else 1.0
        p.brows = {State.ANGRY: 1, State.UPSET: -1}.get(state, 0)
        p.mark = {State.SLEEPY: "sleep", State.THINKING: "think", State.LISTENING: "listen"}.get(
            state, ""
        )
        p.walking = walking
        return p
