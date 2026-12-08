"""Özel fotoğraf profili oluşturma ve silme iletişim kutusu."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core import ProfileManager


class ProfileDialog(QDialog):
    """Kullanıcı tanımlı profilleri listeler, ekler ve siler."""

    def __init__(self, profile_manager: ProfileManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Özel Profil Yönetimi")
        self.setModal(True)
        self.setMinimumWidth(460)
        self._pm = profile_manager

        root = QVBoxLayout(self)
        root.addWidget(QLabel("Kayıtlı Özel Profiller:"))

        self._list = QListWidget()
        root.addWidget(self._list)

        btn_del = QPushButton("Seçili Profili Sil")
        btn_del.clicked.connect(self._on_delete)
        root.addWidget(btn_del)

        form = QFormLayout()
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("Örn: Web Galeri 800×600")
        self._w_spin = QSpinBox()
        self._w_spin.setRange(32, 8000)
        self._w_spin.setValue(800)
        self._h_spin = QSpinBox()
        self._h_spin.setRange(32, 8000)
        self._h_spin.setValue(600)
        self._kb_spin = QSpinBox()
        self._kb_spin.setRange(5, 20000)
        self._kb_spin.setValue(250)

        self._fmt_combo = QComboBox()
        for fmt in ("JPEG", "WEBP", "PNG"):
            self._fmt_combo.addItem(fmt, fmt)

        self._crop_combo = QComboBox()
        self._crop_combo.addItem("Yüz Odaklı Kırp", "face")
        self._crop_combo.addItem("Merkezden Kırp", "center")
        self._crop_combo.addItem("Oranı Koru (Sığdır)", "fit")

        form.addRow("Profil Adı:", self._name_edit)
        form.addRow("Genişlik (px):", self._w_spin)
        form.addRow("Yükseklik (px):", self._h_spin)
        form.addRow("Maks. Boyut (KB):", self._kb_spin)
        form.addRow("Çıkış Formatı:", self._fmt_combo)
        form.addRow("Kırpma Modu:", self._crop_combo)
        root.addLayout(form)

        actions = QHBoxLayout()
        actions.addStretch()
        btn_add = QPushButton("Profil Ekle")
        btn_add.setDefault(True)
        btn_add.clicked.connect(self._on_add)
        btn_close = QPushButton("Kapat")
        btn_close.clicked.connect(self.accept)
        actions.addWidget(btn_add)
        actions.addWidget(btn_close)
        root.addLayout(actions)

        self._refresh_list()

    def _refresh_list(self) -> None:
        self._list.clear()
        for p in self._pm.list_profiles():
            if p.is_custom:
                item = QListWidgetItem(f"{p.name} ({p.width}×{p.height} • {p.max_kb} KB • {p.output_format} / {p.crop_mode})")
                item.setData(Qt.ItemDataRole.UserRole, p.id)
                self._list.addItem(item)

    def _on_add(self) -> None:
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "Eksik Bilgi", "Lütfen bir profil adı girin.")
            return
        self._pm.save_custom_profile(
            name=name,
            width=self._w_spin.value(),
            height=self._h_spin.value(),
            max_kb=self._kb_spin.value(),
            output_format=self._fmt_combo.currentData(),
            crop_mode=self._crop_combo.currentData(),
        )
        self._name_edit.clear()
        self._refresh_list()

    def _on_delete(self) -> None:
        item = self._list.currentItem()
        if not item:
            return
        self._pm.delete_custom_profile(item.data(Qt.ItemDataRole.UserRole))
        self._refresh_list()
