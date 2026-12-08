"""Orijinal ve işlenmiş fotoğrafı yan yana karşılaştırma penceresi."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core import PhotoProcessor, ProcessResult


class CompareDialog(QDialog):
    """Orijinal ve işlenmiş fotoğrafı yan yana gösterir."""

    def __init__(self, result: ProcessResult, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Önce / Sonra — {result.source_path.name}")
        self.setModal(True)
        self.setMinimumSize(780, 480)

        root = QVBoxLayout(self)
        cols = QHBoxLayout()
        cols.setSpacing(16)

        orig_img = PhotoProcessor.load_image(result.source_path)
        raw = orig_img.tobytes("raw", "RGB")
        qimg = QImage(raw, orig_img.width, orig_img.height, orig_img.width * 3, QImage.Format.Format_RGB888).copy()
        orig_pix = QPixmap.fromImage(qimg)
        orig_kb = result.source_path.stat().st_size / 1024.0 if result.source_path.exists() else 0.0

        proc_pix = QPixmap()
        proc_pix.loadFromData(result.output_bytes)

        cols.addWidget(self._make_panel(
            "Orijinal Fotoğraf",
            orig_pix,
            f"{orig_img.width}×{orig_img.height} px • {orig_kb:.1f} KB",
        ))
        cols.addWidget(self._make_panel(
            "İşlenmiş Çıktı",
            proc_pix,
            f"{result.width}×{result.height} px • {result.size_kb:.1f} KB • {result.output_format}",
        ))
        root.addLayout(cols, stretch=1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton("Kapat")
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        root.addLayout(btn_row)

    def _make_panel(self, title: str, pix: QPixmap, meta: str) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        t_lbl = QLabel(title, alignment=Qt.AlignmentFlag.AlignCenter)
        t_lbl.setStyleSheet("font-weight: 700; font-size: 14px;")
        img_lbl = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        img_lbl.setFixedSize(360, 360)
        img_lbl.setObjectName("photoThumb")
        if not pix.isNull():
            img_lbl.setPixmap(pix.scaled(350, 350, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        m_lbl = QLabel(meta, alignment=Qt.AlignmentFlag.AlignCenter)
        m_lbl.setObjectName("mutedLabel")
        lay.addWidget(t_lbl)
        lay.addWidget(img_lbl, alignment=Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(m_lbl)
        return box
