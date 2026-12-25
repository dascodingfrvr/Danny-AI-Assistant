"""Draws Ducky from the current pose."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen

LINE, CREAM, ORANGE = "#B9754A", "#FFF4E4", "#FFA62E"
PINK, DARK_PINK, BLUSH, BROWN = "#F28C8C", "#B9545A", "#FF8F8F", "#3A1C12"
COAT, DARK_COAT = "#8B5A3C", "#553320"


def path(start, *curves) -> QPainterPath:
    """Closed shape built from cubic curves (c1x, c1y, c2x, c2y, x, y)."""
    p = QPainterPath(QPointF(*start))
    for c in curves:
        p.cubicTo(*c)
    p.closeSubpath()
    return p


def shape(painter, p, fill, line=LINE, width=4):
    painter.setBrush(QColor(fill))
    painter.setPen(QPen(QColor(line), width) if line else Qt.PenStyle.NoPen)
    painter.drawPath(p)


def oval(cx, cy, rx, ry) -> QPainterPath:
    p = QPainterPath()
    p.addEllipse(QPointF(cx, cy), rx, ry)
    return p


class DuckArt:
    # ---------- drawing ----------
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(self.SCALE, self.SCALE)

        pose = self.pose
        hop, breathe = pose.hop, pose.breathe

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(60, 40, 30, 40))
        p.drawEllipse(QPointF(300, 610), 150 + hop, 13)
        p.translate(0, hop)

        # Feet
        for x, phase in ((235, 0), (365, math.pi)):
            lift = max(0, math.sin(self.t * 10 + phase)) * 18 if pose.walking else 0
            p.save()
            p.translate(x, 590 - lift)
            shape(
                p,
                path(
                    (-18, -55),
                    (-20, -30, -18, -20, -20, -12),
                    (-70, 10, -55, 28, -15, 17),
                    (0, 30, 15, 28, 22, 16),
                    (65, 25, 55, 0, 20, -12),
                    (16, -30, 18, -45, 18, -55),
                ),
                ORANGE,
            )
            p.restore()

        p.translate(pose.shake, breathe)

        # Tail and body
        shape(
            p,
            path(
                (420, 450),
                (470, 450, 480, 420, 500, 405),
                (495, 435, 505, 440, 515, 440),
                (500, 465, 500, 470, 505, 480),
                (480, 510, 450, 520, 420, 510),
            ),
            CREAM,
        )
        shape(
            p,
            path(
                (235, 335),
                (185, 390, 155, 440, 165, 495),
                (180, 580, 420, 590, 445, 490),
                (455, 430, 405, 370, 365, 335),
            ),
            CREAM,
        )

        # Shirt, jacket halves, collar, tie
        shape(
            p,
            path((245, 345), (240, 400, 260, 500, 300, 500), (350, 500, 370, 390, 355, 345)),
            "#FFFDF8",
            None,
        )
        shape(
            p,
            path(
                (245, 345),
                (200, 360, 170, 440, 160, 490),
                (185, 515, 220, 520, 250, 510),
                (270, 470, 270, 410, 245, 345),
            ),
            COAT,
            DARK_COAT,
        )
        shape(
            p,
            path(
                (355, 345),
                (400, 350, 440, 400, 455, 480),
                (430, 510, 380, 515, 345, 500),
                (330, 450, 335, 390, 355, 345),
            ),
            COAT,
            DARK_COAT,
        )
        for y in (430, 472):
            shape(p, oval(225, y, 9, 9), "#FFE7B8")
        shape(
            p,
            path(
                (285, 370),
                (265, 420, 250, 470, 265, 490),
                (280, 510, 295, 515, 300, 510),
                (325, 470, 325, 420, 310, 370),
            ),
            "#EE7D72",
            DARK_PINK,
        )
        for sx in (-1, 1):
            shape(
                p,
                path(
                    (300, 370),
                    (300 + sx * 20, 340, 300 + sx * 60, 325, 300 + sx * 65, 345),
                    (300 + sx * 60, 385, 300 + sx * 40, 400, 300 + sx * 30, 400),
                    (300 + sx * 20, 385, 300 + sx * 5, 375, 300, 370),
                ),
                "#FFFDF8",
            )

        # Bag strap, bag, holding wing, chick badges
        p.setBrush(Qt.BrushStyle.NoBrush)
        for colour, width in ((LINE, 20), ("#FFF0D6", 13)):
            p.setPen(QPen(QColor(colour), width))
            p.drawLine(225, 350, 375, 475)
        bag = QPainterPath()
        bag.addRoundedRect(QRectF(345, 455, 135, 95), 28, 28)
        shape(p, bag, "#FFF0D6")
        shape(
            p,
            path(
                (350, 465),
                (370, 450, 450, 450, 475, 465),
                (470, 505, 440, 515, 412, 515),
                (380, 515, 355, 500, 350, 465),
            ),
            CREAM,
        )
        shape(
            p,
            path(
                (455, 405),
                (470, 440, 440, 475, 400, 465),
                (380, 450, 395, 425, 420, 430),
                (430, 415, 440, 405, 455, 405),
            ),
            CREAM,
        )
        for x, y, r in ((415, 500, 20), (385, 400, 15)):
            shape(p, oval(x, y, r, r), "#FFD15C", width=3)
            shape(p, oval(x, y + 6, 7, 4), ORANGE, None)
            for dx in (-7, 7):
                shape(p, oval(x + dx, y - 3, 3, 3), BROWN, None)

        self._draw_head(p)

        # Waving wing (rotates around the shoulder)
        p.save()
        p.translate(205, 405)
        swing = math.sin(self.t * 11) * 17 * pose.wave
        p.rotate(-45 * (1 - pose.wave) + swing)
        shape(
            p,
            path(
                (0, -12),
                (-35, -30, -40, -80, -75, -100),
                (-95, -108, -100, -85, -88, -75),
                (-125, -80, -130, -55, -105, -48),
                (-130, -35, -115, -10, -92, -15),
                (-80, 35, -30, 50, 10, 30),
            ),
            CREAM,
        )
        shape(
            p,
            path((10, -18), (-25, -15, -45, 0, -50, 30), (-30, 50, 0, 50, 22, 38)),
            COAT,
            DARK_COAT,
        )
        p.restore()

        if pose.mark == "sleep":
            p.setPen(QColor("#8C7BD8"))
            font = p.font()
            font.setPixelSize(44)
            font.setBold(True)
            p.setFont(font)
            p.drawText(QPointF(470, 90 - (self.t * 15) % 40), "z Z")
        if pose.mark in ("think", "listen"):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#8B5A3C"))
            for n in range(3):
                pulse = math.sin(self.t * 6 - n) * 6
                if pose.mark == "think":
                    p.drawEllipse(QPointF(470 + n * 38, 70 - pulse), 12, 12)
                else:
                    p.drawRoundedRect(
                        QRectF(505 + n * 26, 190 - pulse * 3, 12, 40 + pulse * 6), 6, 6
                    )
        font = p.font()
        font.setPixelSize(54)
        p.setFont(font)
        p.setPen(QColor("black"))
        badges = ("\U0001f512" if self.locked else "") + ("\U0001f441" if self.watching else "")
        p.drawText(QPointF(20, 610), badges)
        p.end()

    def _draw_head(self, p: QPainter) -> None:
        p.save()
        p.translate(300, 340)
        p.rotate(self.pose.tilt)
        p.translate(-300, -340)

        shape(
            p,
            path(
                (285, 50),
                (245, 15, 275, -5, 320, 10),
                (295, 12, 290, 22, 300, 28),
                (330, 0, 375, 5, 385, 30),
                (355, 25, 345, 35, 350, 55),
            ),
            CREAM,
        )
        shape(
            p,
            path(
                (300, 38),
                (195, 38, 135, 110, 135, 200),
                (130, 220, 115, 235, 90, 240),
                (105, 248, 115, 252, 124, 255),
                (108, 268, 98, 278, 76, 284),
                (98, 288, 112, 290, 126, 292),
                (130, 338, 210, 364, 300, 364),
                (390, 364, 470, 338, 474, 292),
                (488, 290, 502, 288, 524, 284),
                (502, 278, 492, 268, 476, 255),
                (485, 252, 495, 248, 510, 240),
                (485, 235, 468, 222, 465, 200),
                (465, 110, 405, 38, 300, 38),
            ),
            CREAM,
        )

        # Bow
        for curves in (
            ((390, 40, 360, 75, 350, 100), (355, 130, 390, 130, 420, 95)),
            ((470, 70, 500, 100, 495, 125), (480, 155, 440, 140, 420, 95)),
        ):
            shape(p, path((420, 95), *curves), PINK, DARK_PINK)
        shape(p, oval(420, 95, 17, 17), "#FFE7B8")

        for x in (180, 422):
            shape(p, oval(x, 285, 42, 25), BLUSH, None)

        self._draw_eyes(p)

        # Beak and mouth
        gape = self.pose.mouth * 45
        if gape > 4:
            shape(
                p,
                path((270, 270), (270, 270 + gape * 1.5, 350, 270 + gape * 1.5, 348, 270)),
                "#E8603C",
            )
        shape(
            p,
            path(
                (250, 265),
                (275, 255, 285, 235, 310, 238),
                (335, 235, 345, 255, 368, 262),
                (340, 290, 275, 290, 250, 265),
            ),
            ORANGE,
        )

        # Glasses
        p.setBrush(QColor(255, 255, 255, 18))
        p.setPen(QPen(QColor("#C98E52"), 7))
        for x in (218, 395):
            p.drawEllipse(QPointF(x, 215), 70, 70)
        p.drawArc(QRectF(284, 195, 45, 30), 20 * 16, 140 * 16)
        p.drawLine(148, 215, 130, 208)
        p.drawLine(465, 215, 482, 208)
        if self.pose.brows:
            slope = 18 * self.pose.brows
            p.setPen(QPen(QColor(BROWN), 11, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(180, 135 - slope), QPointF(255, 135 + slope))
            p.drawLine(QPointF(433, 135 - slope), QPointF(358, 135 + slope))
        if self.pose.brows == 1:
            p.setPen(QPen(QColor("#E5342B"), 8))
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                p.drawLine(160 + dx * 8, 80 + dy * 28, 160 + dx * 8, 80 + dy * 8)
                p.drawLine(160 + dx * 8, 80 + dy * 8, 160 + dx * 28, 80 + dy * 8)
        if self.pose.brows == -1:
            shape(p, oval(185, 285 + (self.t * 30) % 25, 9, 14), "#8FD0FF", None)
        p.restore()

    def _draw_eyes(self, p: QPainter) -> None:
        closed = self.pose.eyes != "open"
        for x, side in ((225, -1), (388, 1)):
            if closed:
                up = -1 if self.pose.eyes == "smile" else 1
                curve = QPainterPath(QPointF(x - 34, 220))
                curve.quadTo(x, 220 + up * 32, x + 34, 220)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(BROWN), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawPath(curve)
                continue
            grow = self.pose.eye_scale
            shape(p, oval(x, 215, 35 * grow, 43 * grow), BROWN, None)
            gx, gy = x + self.look.x() * 7, 215 + self.look.y() * 7
            shape(p, oval(gx, gy + 18, 22, 16), "#8A5230", None)
            shape(p, oval(gx + 10, gy - 17, 12, 12), "#FFFFFF", None)
            shape(p, oval(gx - 13, gy + 14, 5, 5), "#FFFFFF", None)
            p.setPen(QPen(QColor(BROWN), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for dy in (-30, -15):
                p.drawLine(QPointF(x + side * 27, 215 + dy), QPointF(x + side * 45, 205 + dy))
