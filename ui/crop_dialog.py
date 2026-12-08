"""Tekil fotoğraflar için etkileşimli manuel kırpma penceresi."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen, QPixmap, QWheelEvent
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from core import PhotoProcessor, PhotoProfile


class CropCanvas(QWidget):
    """Hedef en-boy oranına kilitli sürüklenebilir kırpma alanı."""

    def __init__(
        self,
        pixmap: QPixmap,
        target_ratio: float,
        initial_box: tuple[int, int, int, int],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setMinimumSize(520, 440)
        self._pixmap = pixmap
        self._img_w = float(pixmap.width())
        self._img_h = float(pixmap.height())
        self._ratio = target_ratio
        self._initial_box = initial_box
        self._crop_box = [float(v) for v in initial_box]
        self._dragging = False
        self._last_pos = QPointF()
        self._scale = 1.0
        self._off_x = 0.0
        self._off_y = 0.0
        self._max_w, self._max_h = self._max_fit_size()

    def _max_fit_size(self) -> tuple[float, float]:
        if self._img_w / self._img_h >= self._ratio:
            h = self._img_h
            return h * self._ratio, h
        w = self._img_w
        return w, w / self._ratio

    def _update_transform(self) -> None:
        pad = 12.0
        avail_w = max(1.0, self.width() - 2 * pad)
        avail_h = max(1.0, self.height() - 2 * pad)
        self._scale = min(avail_w / self._img_w, avail_h / self._img_h)
        self._off_x = (self.width() - self._img_w * self._scale) / 2.0
        self._off_y = (self.height() - self._img_h * self._scale) / 2.0

    def _clamp_box(self, left: float, top: float, w: float, h: float) -> None:
        w = max(20.0 * self._ratio, min(w, self._max_w))
        h = w / self._ratio
        left = max(0.0, min(left, self._img_w - w))
        top = max(0.0, min(top, self._img_h - h))
        self._crop_box = [left, top, left + w, top + h]

    def set_zoom_factor(self, factor: float) -> None:
        """0.25..1.0 aralığındaki ölçek çarpanıyla kırpma kutusunu merkezden boyutlandırır."""
        factor = max(0.25, min(1.0, factor))
        cx = (self._crop_box[0] + self._crop_box[2]) / 2.0
        cy = (self._crop_box[1] + self._crop_box[3]) / 2.0
        new_w = self._max_w * factor
        new_h = new_w / self._ratio
        self._clamp_box(cx - new_w / 2.0, cy - new_h / 2.0, new_w, new_h)
        self.update()

    def current_factor(self) -> float:
        return (self._crop_box[2] - self._crop_box[0]) / max(1.0, self._max_w)

    def reset_crop(self, box: tuple[int, int, int, int]) -> None:
        self._crop_box = [float(v) for v in box]
        self.update()

    def crop_box(self) -> tuple[int, int, int, int]:
        l, t, r, b = self._crop_box
        return (
            max(0, int(round(l))),
            max(0, int(round(t))),
            min(int(self._img_w), max(1, int(round(r)))),
            min(int(self._img_h), max(1, int(round(b)))),
        )

    def paintEvent(self, _event) -> None:
        self._update_transform()
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#1f2328"))

        img_rect = QRectF(
            self._off_x, self._off_y, self._img_w * self._scale, self._img_h * self._scale
        )
        painter.drawPixmap(img_rect.toRect(), self._pixmap)

        l, t, r, b = self._crop_box
        crop_rect = QRectF(
            self._off_x + l * self._scale,
            self._off_y + t * self._scale,
            (r - l) * self._scale,
            (b - t) * self._scale,
        )

        shade = QColor(0, 0, 0, 140)
        painter.fillRect(QRectF(img_rect.left(), img_rect.top(), img_rect.width(), crop_rect.top() - img_rect.top()), shade)
        painter.fillRect(QRectF(img_rect.left(), crop_rect.bottom(), img_rect.width(), img_rect.bottom() - crop_rect.bottom()), shade)
        painter.fillRect(QRectF(img_rect.left(), crop_rect.top(), crop_rect.left() - img_rect.left(), crop_rect.height()), shade)
        painter.fillRect(QRectF(crop_rect.right(), crop_rect.top(), img_rect.right() - crop_rect.right(), crop_rect.height()), shade)

        painter.setPen(QPen(QColor("#0969da"), 2))
        painter.drawRect(crop_rect)

    def mousePressEvent(self, event: QMouseEvent | None) -> None:
        if event and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._last_pos = event.position()

    def mouseMoveEvent(self, event: QMouseEvent | None) -> None:
        if event and self._dragging:
            dx = (event.position().x() - self._last_pos.x()) / max(0.01, self._scale)
            dy = (event.position().y() - self._last_pos.y()) / max(0.01, self._scale)
            self._last_pos = event.position()
            w = self._crop_box[2] - self._crop_box[0]
            h = self._crop_box[3] - self._crop_box[1]
            self._clamp_box(self._crop_box[0] + dx, self._crop_box[1] + dy, w, h)
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent | None) -> None:
        if event and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False

    def wheelEvent(self, event: QWheelEvent | None) -> None:
        if event:
            delta = -0.05 if event.angleDelta().y() > 0 else 0.05
            self.set_zoom_factor(self.current_factor() + delta)


class CropDialog(QDialog):
    """Tekil fotoğraf için manuel kırpma iletişim kutusu."""

    def __init__(
        self,
        source_path: Path,
        profile: PhotoProfile,
        initial_box: tuple[int, int, int, int],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Manuel Kırpma — {source_path.name}")
        self.setModal(True)

        img = PhotoProcessor.load_image(source_path)
        raw = img.tobytes("raw", "RGB")
        qimg = QImage(raw, img.width, img.height, img.width * 3, QImage.Format.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(qimg)

        root = QVBoxLayout(self)
        root.addWidget(QLabel("Çerçeveyi fareyle sürükleyin, boyut için kaydırıcıyı veya fare tekerleğini kullanın."))

        self._canvas = CropCanvas(pixmap, profile.aspect_ratio, initial_box, self)
        root.addWidget(self._canvas, stretch=1)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Çerçeve Boyutu:"))
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(25, 100)
        self._slider.setValue(max(25, min(100, int(round(self._canvas.current_factor() * 100)))))
        self._slider.valueChanged.connect(lambda v: self._canvas.set_zoom_factor(v / 100.0))
        controls.addWidget(self._slider, stretch=1)

        btn_reset = QPushButton("Sıfırla")
        btn_reset.clicked.connect(lambda: self._reset(initial_box))
        btn_cancel = QPushButton("İptal")
        btn_cancel.clicked.connect(self.reject)
        btn_apply = QPushButton("Kırpmayı Uygula")
        btn_apply.setDefault(True)
        btn_apply.clicked.connect(self.accept)
        for btn in (btn_reset, btn_cancel, btn_apply):
            controls.addWidget(btn)
        root.addLayout(controls)

    def _reset(self, initial_box: tuple[int, int, int, int]) -> None:
        self._canvas.reset_crop(initial_box)
        self._slider.setValue(max(25, min(100, int(round(self._canvas.current_factor() * 100)))))

    def selected_crop_box(self) -> tuple[int, int, int, int]:
        """Kullanıcının seçtiği kırpma kutusunu döndürür."""
        return self._canvas.crop_box()
