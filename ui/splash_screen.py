from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import QSplashScreen


class ResearchStudioSplash(QSplashScreen):
    VERSION = "Version 0.9.0"
    def __init__(self):
        self.base_pixmap = QPixmap(640, 360)
        self.base_pixmap.fill(QColor("#17212b"))
        painter = QPainter(self.base_pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor("#2ecc71")); painter.setPen(Qt.NoPen)
        painter.drawEllipse(260, 70, 120, 120)
        painter.setPen(QColor("#17212b")); painter.setFont(QFont("Arial", 56, QFont.Bold))
        painter.drawText(292, 157, "R")
        painter.setPen(QColor("white")); painter.setFont(QFont("Arial", 27, QFont.Bold))
        painter.drawText(190, 245, "RESEARCH STUDIO")
        painter.setFont(QFont("Arial", 11))
        painter.drawText(205, 275, "Market intelligence for handmade businesses")
        painter.setFont(QFont("Arial", 10))
        painter.drawText(275, 302, self.VERSION)
        painter.end()
        super().__init__(self.base_pixmap)
        self.set_stage("Starting…", 0)

    def set_stage(self, message, progress=0):
        pixmap = self.base_pixmap.copy()
        painter = QPainter(pixmap)
        painter.setBrush(QColor("#31404f")); painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(120, 322, 400, 12, 6, 6)
        painter.setBrush(QColor("#2ecc71"))
        painter.drawRoundedRect(120, 322, int(400 * max(0, min(progress, 100)) / 100), 12, 6, 6)
        painter.setPen(QColor("white")); painter.setFont(QFont("Arial", 10))
        painter.drawText(120, 345, message)
        painter.end()
        self.setPixmap(pixmap)
