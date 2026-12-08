"""İşlenen fotoğrafları duyarlı (responsive) kart ızgarası olarak gösterir."""

from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QContextMenuEvent, QMouseEvent, QPixmap, QResizeEvent
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QMenu,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.processor import ProcessResult


class PhotoCard(QFrame):
    """Tek bir işlenmiş fotoğrafın küçük resmini, boyutunu ve bağlam menüsünü sunar."""

    clicked = pyqtSignal(int)
    compare_requested = pyqtSignal(int)
    rotate_requested = pyqtSignal(int)
    remove_requested = pyqtSignal(int)

    def __init__(self, index: int, result: ProcessResult, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.index = index
        self.result = result
        self.setObjectName("photoCard")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setFixedSize(176, 240)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(5)

        self._thumb = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self._thumb.setObjectName("photoThumb")
        self._thumb.setFixedSize(156, 148)

        self._name_lbl = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self._name_lbl.setObjectName("cardName")

        self._meta_lbl = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self._meta_lbl.setObjectName("cardMeta")

        self._status_lbl = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self._thumb)
        layout.addWidget(self._name_lbl)
        layout.addWidget(self._meta_lbl)
        layout.addWidget(self._status_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

        self.update_result(result)

    def update_result(self, result: ProcessResult) -> None:
        """Kart içeriğini güncel ProcessResult ile yeniler."""
        self.result = result
        pix = QPixmap()
        pix.loadFromData(result.output_bytes)
        if not pix.isNull():
            scaled = pix.scaled(
                148,
                148,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._thumb.setPixmap(scaled)

        name = result.source_path.name
        short_name = name if len(name) <= 20 else f"{name[:17]}..."
        self._name_lbl.setText(short_name)
        self._name_lbl.setToolTip(str(result.source_path))
        self._meta_lbl.setText(f"{result.width}×{result.height} • {result.size_kb:.1f} KB • {result.output_format}")

        if result.warning:
            self._status_lbl.setText("⚠ Merkez Kırpma" if not result.face_detected else "⚠ Uyarı")
            self._status_lbl.setObjectName("badgeWarn")
            self.setToolTip(f"{result.warning}\n(Sağ tık: Karşılaştır / Döndür / Kaldır)")
        elif result.crop_mode == "face":
            self._status_lbl.setText("✓ Yüz Algılandı")
            self._status_lbl.setObjectName("badgeOk")
            self.setToolTip("Sol tık: Manuel kırp • Sağ tık: Diğer işlemler")
        else:
            self._status_lbl.setText("✓ Hazır")
            self._status_lbl.setObjectName("badgeOk")
            self.setToolTip("Sol tık: Manuel kırp • Sağ tık: Diğer işlemler")

        self._status_lbl.style().unpolish(self._status_lbl)
        self._status_lbl.style().polish(self._status_lbl)

    def mousePressEvent(self, event: QMouseEvent | None) -> None:
        if event and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.index)
        super().mousePressEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent | None) -> None:
        if not event:
            return
        menu = QMenu(self)
        act_crop = menu.addAction("Manuel Kırp...")
        act_cmp = menu.addAction("Önce / Sonra Karşılaştır")
        act_rot = menu.addAction("90° Saat Yönünde Döndür")
        menu.addSeparator()
        act_rem = menu.addAction("Listeden Kaldır")
        chosen = menu.exec(event.globalPos())
        if chosen == act_crop:
            self.clicked.emit(self.index)
        elif chosen == act_cmp:
            self.compare_requested.emit(self.index)
        elif chosen == act_rot:
            self.rotate_requested.emit(self.index)
        elif chosen == act_rem:
            self.remove_requested.emit(self.index)


class PreviewGrid(QScrollArea):
    """Kartları pencere genişliğine göre duyarlı ızgara olarak düzenler."""

    card_clicked = pyqtSignal(int)
    compare_requested = pyqtSignal(int)
    rotate_requested = pyqtSignal(int)
    remove_requested = pyqtSignal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("previewScroll")
        self.setWidgetResizable(True)

        self._container = QWidget()
        self._container.setObjectName("previewContainer")
        self._grid = QGridLayout(self._container)
        self._grid.setContentsMargins(14, 14, 14, 14)
        self._grid.setSpacing(12)
        self._grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.setWidget(self._container)

        self._cards: dict[int, PhotoCard] = {}
        self._warnings_only = False
        self._cols = 4

    def _compute_columns(self) -> int:
        return max(1, (self.viewport().width() - 28) // 188)

    def _relayout(self) -> None:
        self._cols = self._compute_columns()
        for card in self._cards.values():
            self._grid.removeWidget(card)
        vis_idx = 0
        for idx in sorted(self._cards):
            card = self._cards[idx]
            show = (not self._warnings_only) or bool(card.result.warning)
            card.setVisible(show)
            if show:
                row, col = divmod(vis_idx, self._cols)
                self._grid.addWidget(card, row, col)
                vis_idx += 1

    def resizeEvent(self, event: QResizeEvent | None) -> None:
        super().resizeEvent(event)
        if self._cards and self._compute_columns() != self._cols:
            self._relayout()

    def set_filter_warnings_only(self, enabled: bool) -> None:
        """Yalnızca uyarılı kartları gösterme filtresini açar/kapatır."""
        self._warnings_only = enabled
        self._relayout()

    def clear_cards(self) -> None:
        """Tüm önizleme kartlarını temizler."""
        for card in self._cards.values():
            self._grid.removeWidget(card)
            card.deleteLater()
        self._cards.clear()

    def add_card(self, index: int, result: ProcessResult) -> None:
        """Yeni bir fotoğraf kartını ızgaraya ekler."""
        if index in self._cards:
            self.update_card(index, result)
            return
        card = PhotoCard(index, result, self._container)
        card.clicked.connect(self.card_clicked.emit)
        card.compare_requested.connect(self.compare_requested.emit)
        card.rotate_requested.connect(self.rotate_requested.emit)
        card.remove_requested.connect(self.remove_requested.emit)
        self._cards[index] = card
        self._relayout()

    def update_card(self, index: int, result: ProcessResult) -> None:
        """Mevcut kartı günceller."""
        if index in self._cards:
            self._cards[index].update_result(result)
            if self._warnings_only:
                self._relayout()

    def rebuild(self, results: list[ProcessResult]) -> None:
        """Kart listesini baştan oluşturur (öğe silme sonrası indeks eşlemesi için)."""
        self.clear_cards()
        for idx, res in enumerate(results):
            card = PhotoCard(idx, res, self._container)
            card.clicked.connect(self.card_clicked.emit)
            card.compare_requested.connect(self.compare_requested.emit)
            card.rotate_requested.connect(self.rotate_requested.emit)
            card.remove_requested.connect(self.remove_requested.emit)
            self._cards[idx] = card
        self._relayout()

    def card_count(self) -> int:
        """Izgaradaki toplam kart sayısını döndürür."""
        return len(self._cards)
