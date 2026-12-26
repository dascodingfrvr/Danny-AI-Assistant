"""Draws Danny from his original artwork and animates it around the face."""

import array
import json
import math
import random
import wave
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

ASSETS = Path(__file__).with_name("assets")
# Landmarks measured on the artwork
EYES = (  # each outline includes the upper lashes, so a shut eye leaves no second line
    ((662, 292), (687, 287), (712, 291), (736, 300), (757, 323), (750, 333), (733, 334), (697, 327), (683, 317)),
    ((833, 343), (850, 336), (873, 338), (894, 345), (911, 358), (890, 369), (873, 372), (858, 369), (840, 359)),
)
MOUTH, MOUTH_ANGLE = (760, 453), 14

# half width, opening, corner lift, strength (0 leaves the original mouth untouched)
MOUTHS = {"rest": (42, 0, 2, 0), "smile": (44, 0, 12, 1), "happy": (44, 26, 12, 1),
          "talk": (28, 11, 2, 1), "open": (32, 25, 2, 1), "surprised": (18, 30, 0, 1),
          "sad": (34, 0, -13, 1), "angry": (33, 3, -5, 1)}
FACE = {"HAPPY": "happy", "WAVE": "smile", "SURPRISED": "surprised", "UPSET": "sad",
        "ANGRY": "angry", "LISTENING": "smile", "CURIOUS": "smile"}
# wag speed (rad/s), swing (degrees), resting angle (+ raises the tail)
TAIL = {"HAPPY": (11, 11, 3), "WAVE": (9, 9, 2), "SPEAKING": (5, 5, 1), "SURPRISED": (3, 2, 8),
        "CURIOUS": (3, 3, 7), "LISTENING": (3, 3, 4), "UPSET": (1.2, 1.5, -10),
        "SLEEPY": (0.8, 1.2, -12), "ANGRY": (15, 1.2, 5)}


def wav_levels(path: str, fps: int = 30) -> list[float]:
    """Loudness (0 to 1) of a 16-bit WAV, such as Piper's output."""
    with wave.open(str(path), "rb") as f:
        rate, channels = f.getframerate(), f.getnchannels()
        samples = array.array("h", f.readframes(f.getnframes()))
    step = max(1, rate // fps) * channels
    rms = [math.sqrt(sum(v * v for v in samples[i:i + step]) / step) for i in range(0, len(samples), step)]
    peak = max(rms, default=0) or 1
    return [min(1.0, v / peak * 1.4) for v in rms]


class DuckArt:
    _rig = None
    voice_level = None  # set 0..1 yourself for live audio
    _levels, _voice_start = None, 0.0

    def start_lipsync(self, wav_path: str) -> None:
        """Call on the GUI thread at the moment playback starts."""
        self._levels, self._voice_start = wav_levels(wav_path), self.t

    def stop_lipsync(self) -> None:
        self._levels = None

    def _load(self) -> None:
        self._rig = json.loads((ASSETS / "rig.json").read_text())
        self._tail = QPixmap(str(ASSETS / "tail_full.png"))
        self._body = QPixmap(str(ASSETS / "body_clean.png"))
        if self._tail.isNull() or self._body.isNull():
            raise FileNotFoundError(f"Missing artwork in {ASSETS}")
        image = self._body.toImage()
        offset = self._rig["offset"]
        self._skin = image.pixelColor(705 + offset, 352)
        self._lip_skin = image.pixelColor(752 + offset, 478)
        self._face = dict(zip(("w", "h", "c", "a"), MOUTHS["rest"]))
        self._lid, self._phase, self._angle = 0.0, 0.0, 0.0
        self._last, self._next_blink = self.t, self.t + 3

    def _voice(self, mood: str) -> float | None:
        if self._levels is not None:
            i = int((self.t - self._voice_start) * 30)
            if 0 <= i < len(self._levels):
                return self._levels[i]
            self._levels = None
        if self.voice_level is not None:
            return self.voice_level
        if mood != "SPEAKING":
            return None
        # fallback without audio: uneven syllables with short pauses
        return max(0.0, 0.5 * math.sin(self.t * 11) + 0.35 * math.sin(self.t * 6.7) + 0.25)

    def _advance(self, mood: str) -> None:
        dt = max(0.0, min(0.05, self.t - self._last))
        self._last = self.t
        ease = min(1.0, dt * 9)

        voice = self._voice(mood)
        if voice is None:
            target, rate = MOUTHS[FACE.get(mood, "rest")], ease
        else:
            shape = "rest" if voice < 0.08 else "talk" if voice < 0.45 else "open"
            target = MOUTHS[shape] if shape != "rest" else (38, 0, 3, 1)
            rate = min(1.0, dt * 25)
        for key, value in zip(("w", "h", "c", "a"), target):
            self._face[key] += (value - self._face[key]) * rate

        if self.t > self._next_blink + 0.14:
            self._next_blink = self.t + random.uniform(2.5, 6)
        lid = {"SLEEPY": 0.75, "ANGRY": 0.38, "UPSET": 0.28, "THINKING": 0.2, "HAPPY": 0.0}.get(mood, 0.0)
        blinking = self.t >= self._next_blink
        self._lid += ((1.0 if blinking else lid) - self._lid) * min(1.0, dt * (30 if blinking else 8))

        speed, swing, rest = TAIL.get(mood, (2.2, 3.5, 0))
        self._phase += dt * speed
        wag = rest + swing * (math.sin(self._phase) + 0.18 * math.sin(self._phase * 2 - 1))
        self._angle += (wag - self._angle) * min(1.0, dt * 14)

    def paintEvent(self, event) -> None:
        if self._rig is None:
            self._load()
        mood = self.state.name
        self._advance(mood)
        left, top, right, bottom = self._rig["view"]
        offset, (px, py) = self._rig["offset"], self._rig["pivot"]
        scale = min(self.width() / (right - left), self.height() / (bottom - top))

        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        # fit the whole character in the window, standing on its bottom edge
        p.translate((self.width() - (right - left) * scale) / 2, self.height())
        p.scale(scale, scale)
        p.translate(-left, -bottom)

        pose = self.pose
        p.save()
        anchor = QPointF(offset + 656, bottom)
        p.translate(anchor + QPointF(pose.shake, min(0, pose.hop) * 0.6))
        p.rotate(pose.tilt * 0.2 + (2 if mood == "CURIOUS" else 0))
        p.scale(1, 1 + pose.breathe * 0.0015)
        p.translate(-anchor)

        p.save()
        p.translate(px, py)
        p.rotate(self._angle)
        p.translate(-px, -py)
        p.drawPixmap(0, 0, self._tail)
        p.restore()
        p.drawPixmap(0, 0, self._body)

        p.translate(offset, 0)
        self._draw_eyes(p, mood)
        self._draw_mouth(p)
        p.restore()
        self._draw_effects(p, mood, offset)
        p.end()

    def _draw_eyes(self, p: QPainter, mood: str) -> None:
        if self._lid < 0.04:
            return  # his own eyes, untouched
        for points in EYES:
            eye = QPainterPath()
            eye.addPolygon(QPolygonF([QPointF(*v) for v in points]))
            box = eye.boundingRect()
            (x0, y0), (x1, y1) = points[0], points[4]
            slope = (y1 - y0) / (x1 - x0)
            drop = box.height() * self._lid * 0.85
            edge = QPainterPath(QPointF(x0, y0 + drop * 0.5))
            bend = -10 if mood == "HAPPY" else 8
            mid = (x0 + x1) / 2
            edge.quadTo(mid, y0 + slope * (mid - x0) + drop + bend * self._lid, x1, y1 + drop * 0.3)
            cover = QPainterPath(edge)
            cover.lineTo(x1, box.top() - 10)
            cover.lineTo(x0, box.top() - 10)
            cover.closeSubpath()
            if self._lid > 0.9:
                cover = eye  # fully shut
            p.fillPath(eye.intersected(cover), self._skin)
            p.strokePath(edge, QPen(QColor("#3B1E14"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))

    def _draw_mouth(self, p: QPainter) -> None:
        w, h, c, strength = (self._face[k] for k in ("w", "h", "c", "a"))
        if strength < 0.05:
            return  # his own mouth, untouched
        p.save()
        p.translate(*MOUTH)
        p.rotate(MOUTH_ANGLE)
        p.setOpacity(min(1.0, strength * 2))
        cover = QPainterPath(QPointF(-44, -3))
        cover.quadTo(-4, -5, 46, 1)
        p.strokePath(cover, QPen(self._lip_skin, 14, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        mouth = QPainterPath(QPointF(-w, -c * 0.5))
        mouth.quadTo(0, c - h * 0.25, w, -c * 0.5)
        mouth.quadTo(0, c + h * 1.7, -w, -c * 0.5)
        if h > 2:
            p.fillPath(mouth, QColor("#6E2A26"))
            if h > 16:
                p.save()
                p.setClipPath(mouth)
                p.fillRect(QRectF(-w, -20, 2 * w, 20 + c * 0.3), QColor("#FBF1E8"))
                p.fillPath(self._ellipse(0, c * 0.5 + h * 0.8, w * 0.6, h * 0.3), QColor("#D9756C"))
                p.restore()
        p.strokePath(mouth, QPen(QColor("#5B2A1E"), 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.restore()

    @staticmethod
    def _ellipse(x, y, rx, ry) -> QPainterPath:
        path = QPainterPath()
        path.addEllipse(QPointF(x, y), rx, ry)
        return path

    def _draw_effects(self, p: QPainter, mood: str, offset: int) -> None:
        font = p.font()
        font.setPixelSize(80)
        font.setBold(True)
        p.setFont(font)
        if mood == "SLEEPY":
            p.setPen(QColor("#8C7BD8"))
            p.drawText(QPointF(offset + 1100, 220 - (self.t * 25) % 70), "z Z")
        if mood in ("THINKING", "LISTENING"):
            for n in range(3):
                pulse = math.sin(self.t * 5 - n) * 12
                p.fillPath(self._ellipse(offset + 1070 + n * 75, 170 - pulse, 22, 22), QColor("#F2A93B"))
        if mood == "ANGRY":
            p.setPen(QColor("#E5342B"))
            p.drawText(QPointF(offset + 290, 190), "\U0001F4A2")
        p.setPen(QColor("black"))
        badges = ("\U0001F4CC" if self.locked else "") + ("\U0001F441" if self.watching else "")
        p.drawText(QPointF(offset + 20, 130), badges)
