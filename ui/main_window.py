"""eOkul-Foto modern stüdyo ana penceresi ve arka plan işleme iş parçacığı."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStackedWidget,
    QVBoxLayout, QWidget,
)

from core import (
    Adjustments, AppSettings, PhotoProcessor, PhotoProfile, ProcessResult,
    ProfileManager, SettingsManager, build_rename_plan,
    export_contact_sheet_pdf, export_to_folder, export_to_zip, load_class_list,
)
from core.profiles import FORMAT_EXTENSIONS
from ui.compare_dialog import CompareDialog
from ui.crop_dialog import CropDialog
from ui.preview_grid import PreviewGrid
from ui.profile_dialog import ProfileDialog
from ui.theme import get_stylesheet

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


class ProcessWorker(QThread):
    """Fotoğrafları arayüzü dondurmadan arka planda işler."""

    progress = pyqtSignal(int, int)
    item_done = pyqtSignal(int, object)
    finished_all = pyqtSignal(int)
    error_occurred = pyqtSignal(str)

    def __init__(
        self, processor: PhotoProcessor, source_paths: list[Path], profile: PhotoProfile,
        adjustments: Adjustments, format_override: Optional[str], crop_mode_override: Optional[str],
        extra_rotations: dict[Path, int],
    ) -> None:
        super().__init__()
        self._processor, self._paths, self._profile = processor, source_paths, profile
        self._adj, self._fmt, self._crop_mode = adjustments, format_override, crop_mode_override
        self._extra_rot = extra_rotations
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        total, done = len(self._paths), 0
        for idx, path in enumerate(self._paths):
            if self._cancelled:
                break
            try:
                extra = self._extra_rot.get(path, 0)
                adj = replace(self._adj, rotate_deg=(self._adj.rotate_deg + extra) % 360) if extra else self._adj
                res = self._processor.process_image(
                    path, self._profile, adjustments=adj, format_override=self._fmt, crop_mode_override=self._crop_mode
                )
                self.item_done.emit(idx, res)
                done += 1
            except Exception as exc:
                self.error_occurred.emit(f"{path.name}: {exc}")
            self.progress.emit(idx + 1, total)
        self.finished_all.emit(done)


class MainWindow(QMainWindow):
    """eOkul-Foto ve genel amaçlı stüdyo arayüzü."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("eOkul-Foto — Çevrimdışı Fotoğraf Stüdyosu")
        self.setMinimumSize(1140, 740)
        self.setAcceptDrops(True)

        self.profile_manager = ProfileManager()
        self.settings_manager = SettingsManager()
        self._app_settings = self.settings_manager.load()
        self.processor = PhotoProcessor()

        self.source_paths: list[Path] = []
        self.results: list[ProcessResult] = []
        self.class_list: list[tuple[str, str]] = []
        self._extra_rotations: dict[Path, int] = {}
        self.wm_logo_path: Optional[Path] = None
        self._worker: Optional[ProcessWorker] = None
        self._dark_mode = self._app_settings.dark_mode

        self._build_ui()
        self._load_profiles()
        self._restore_settings()

    def _build_ui(self) -> None:
        central = QWidget(self)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)
        root.addWidget(self._build_header())

        body = QSplitter(Qt.Orientation.Horizontal)
        body.setChildrenCollapsible(False)
        self._sidebar_scroll = self._build_sidebar()
        body.addWidget(self._sidebar_scroll)
        body.addWidget(self._build_workspace())
        body.setStretchFactor(0, 0)
        body.setStretchFactor(1, 1)
        body.setSizes([390, 750])
        root.addWidget(body, stretch=1)

        root.addWidget(self._build_footer())
        self.setCentralWidget(central)
        self._connect_signals()

    def _build_header(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("headerBar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(8)

        icon_path = Path(__file__).resolve().parent.parent / "assets" / "icon.png"
        if icon_path.exists():
            logo = QLabel()
            logo.setPixmap(QPixmap(str(icon_path)).scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            lay.addWidget(logo)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        t_lbl = QLabel("eOkul-Foto")
        t_lbl.setObjectName("appTitle")
        s_lbl = QLabel("Çevrimdışı Fotoğraf Stüdyosu • e-Okul / MEBBİS / Genel")
        s_lbl.setObjectName("appSubtitle")
        titles.addWidget(t_lbl)
        titles.addWidget(s_lbl)
        lay.addLayout(titles)
        lay.addStretch()

        self.btn_theme = QPushButton("Açık Tema" if self._dark_mode else "Koyu Tema")
        self.btn_add_files = QPushButton("Dosya Ekle")
        self.btn_add_dir = QPushButton("Klasör Ekle")
        self.btn_start = QPushButton("İşlemi Başlat")
        self.btn_start.setObjectName("btnPrimary")
        self.btn_stop = QPushButton("Durdur")
        self.btn_stop.setObjectName("btnDanger")
        self.btn_stop.setEnabled(False)
        self.btn_save = QPushButton("Tümünü Kaydet")
        self.btn_save.setObjectName("btnSuccess")
        self.btn_clear = QPushButton("Temizle")

        for btn in (self.btn_theme, self.btn_add_files, self.btn_add_dir, self.btn_start, self.btn_stop, self.btn_save, self.btn_clear):
            lay.addWidget(btn)
        return bar

    @staticmethod
    def _fit_combo(combo: QComboBox) -> QComboBox:
        combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(10)
        combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return combo

    @staticmethod
    def _prep_form(form: QFormLayout) -> QFormLayout:
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(6)
        return form

    def _build_sidebar(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setObjectName("sidebarScroll")
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(385)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        panel = QWidget()
        panel.setObjectName("sidebarPanel")
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(0, 0, 10, 0)
        lay.setSpacing(10)

        # 1. Profil ve Çıktı
        g_prof = QGroupBox("Profil ve Çıktı")
        p_lay = QVBoxLayout(g_prof)
        p_lay.setSpacing(8)
        self.profile_combo = self._fit_combo(QComboBox())
        p_lay.addWidget(self.profile_combo)
        self.btn_profiles = QPushButton("Özel Profil...")
        p_lay.addWidget(self.btn_profiles)
        p_form = self._prep_form(QFormLayout())
        self.format_combo = self._fit_combo(QComboBox())
        for label, val in (("Profil Varsayılanı", None), ("JPEG", "JPEG"), ("WEBP", "WEBP"), ("PNG", "PNG")):
            self.format_combo.addItem(label, val)
        self.crop_mode_combo = self._fit_combo(QComboBox())
        for label, val in (("Profil Varsayılanı", None), ("Yüz Odaklı", "face"), ("Merkez Kırp", "center"), ("Oranı Koru", "fit")):
            self.crop_mode_combo.addItem(label, val)
        p_form.addRow("Format:", self.format_combo)
        p_form.addRow("Kırpma:", self.crop_mode_combo)
        p_lay.addLayout(p_form)
        lay.addWidget(g_prof)

        # 2. Görüntü Düzenleme
        g_adj = QGroupBox("Görüntü Düzenleme")
        a_lay = QVBoxLayout(g_adj)
        a_form = self._prep_form(QFormLayout())
        self.rotate_combo = self._fit_combo(QComboBox())
        for deg in (0, 90, 180, 270):
            self.rotate_combo.addItem(f"{deg}°", deg)
        self.brightness_spin = QSpinBox()
        self.brightness_spin.setRange(-40, 40)
        self.brightness_spin.setSuffix("%")
        self.contrast_spin = QSpinBox()
        self.contrast_spin.setRange(-40, 40)
        self.contrast_spin.setSuffix("%")
        a_form.addRow("Döndür:", self.rotate_combo)
        a_form.addRow("Parlaklık:", self.brightness_spin)
        a_form.addRow("Kontrast:", self.contrast_spin)
        a_lay.addLayout(a_form)
        self.enhance_check = QCheckBox("Oto Işık / Kontrast")
        self.grayscale_check = QCheckBox("Siyah-Beyaz")
        self.whiten_bg_check = QCheckBox("Arka Planı Beyazlat")
        a_lay.addWidget(self.enhance_check)
        a_lay.addWidget(self.grayscale_check)
        a_lay.addWidget(self.whiten_bg_check)
        self.btn_reset_adj = QPushButton("Ayarları Sıfırla")
        a_lay.addWidget(self.btn_reset_adj)
        lay.addWidget(g_adj)

        # 3. Filigran (Metin / Logo)
        g_wm = QGroupBox("Filigran (Metin / Logo)")
        w_lay = QVBoxLayout(g_wm)
        w_form = self._prep_form(QFormLayout())
        self.watermark_text_edit = QLineEdit()
        self.watermark_text_edit.setPlaceholderText("Okul adı veya metin")
        self.watermark_text_edit.setMinimumWidth(80)
        self.watermark_pos_combo = self._fit_combo(QComboBox())
        for label, pos in (("Sağ Alt", "br"), ("Sol Alt", "bl"), ("Sağ Üst", "tr"), ("Sol Üst", "tl"), ("Orta", "center")):
            self.watermark_pos_combo.addItem(label, pos)
        w_form.addRow("Metin:", self.watermark_text_edit)
        w_form.addRow("Konum:", self.watermark_pos_combo)
        w_lay.addLayout(w_form)
        w_btns = QHBoxLayout()
        self.btn_wm_logo = QPushButton("Logo Seç")
        self.btn_wm_clear = QPushButton("Temizle")
        w_btns.addWidget(self.btn_wm_logo)
        w_btns.addWidget(self.btn_wm_clear)
        w_lay.addLayout(w_btns)
        self.wm_logo_lbl = QLabel("Logo seçilmedi")
        self.wm_logo_lbl.setObjectName("mutedLabel")
        self.wm_logo_lbl.setWordWrap(True)
        w_lay.addWidget(self.wm_logo_lbl)
        lay.addWidget(g_wm)

        # 4. İsimlendirme ve Sınıf Listesi
        g_ren = QGroupBox("İsimlendirme ve Çıktı")
        r_lay = QVBoxLayout(g_ren)
        self.rename_mode_combo = self._fit_combo(QComboBox())
        for label, mode in (
            ("Dosya Adından No (e-Okul)", "filename"),
            ("Sınıf Listesi Sırasıyla", "order"),
            ("Ad Soyad Eşleştir", "name_match"),
            ("Orijinal Adı Koru (Genel)", "keep"),
            ("Ön Ek + Sıra No (Genel)", "sequence"),
        ):
            self.rename_mode_combo.addItem(label, mode)
        r_lay.addWidget(self.rename_mode_combo)
        r_form = self._prep_form(QFormLayout())
        self.prefix_edit = QLineEdit("foto")
        self.prefix_edit.setMinimumWidth(80)
        self.prefix_edit.setEnabled(False)
        r_form.addRow("Ön Ek:", self.prefix_edit)
        r_lay.addLayout(r_form)
        self.preserve_tree_check = QCheckBox("Alt Klasörleri Koru")
        r_lay.addWidget(self.preserve_tree_check)
        self.btn_load_list = QPushButton("Sınıf Listesi (CSV/TXT)")
        r_lay.addWidget(self.btn_load_list)
        self.list_status_lbl = QLabel("Liste yüklenmedi")
        self.list_status_lbl.setObjectName("mutedLabel")
        self.list_status_lbl.setWordWrap(True)
        r_lay.addWidget(self.list_status_lbl)
        lay.addWidget(g_ren)

        lay.addStretch()
        scroll.setWidget(panel)
        return scroll

    def _build_workspace(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        self.summary_label = QLabel("Önizleme Alanı — Sol tık: Manuel kırp • Sağ tık: Karşılaştır / Döndür / Kaldır")
        self.summary_label.setObjectName("mutedLabel")
        bar.addWidget(self.summary_label)
        bar.addStretch()
        self.filter_warn_check = QCheckBox("Sadece Uyarılılar")
        self.btn_export_zip = QPushButton("ZIP Olarak Kaydet")
        self.btn_export_pdf = QPushButton("A4 PDF Albüm")
        bar.addWidget(self.filter_warn_check)
        bar.addWidget(self.btn_export_zip)
        bar.addWidget(self.btn_export_pdf)
        lay.addLayout(bar)

        self.workspace_stack = QStackedWidget()
        drop_card = QFrame()
        drop_card.setObjectName("dropCard")
        d_lay = QVBoxLayout(drop_card)
        d_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d_lay.setSpacing(8)
        d_title = QLabel("Fotoğrafları veya Klasörü Buraya Sürükleyin")
        d_title.setObjectName("dropTitle")
        d_sub = QLabel("Desteklenen formatlar: JPG, JPEG, PNG, BMP, WEBP, TIFF • %100 Çevrimdışı")
        d_sub.setObjectName("mutedLabel")
        self.drop_count_lbl = QLabel("Henüz fotoğraf yüklenmedi — Dosya Ekle veya sürükle-bırak kullanın")
        self.drop_count_lbl.setObjectName("mutedLabel")
        d_lay.addWidget(d_title, alignment=Qt.AlignmentFlag.AlignCenter)
        d_lay.addWidget(d_sub, alignment=Qt.AlignmentFlag.AlignCenter)
        d_lay.addWidget(self.drop_count_lbl, alignment=Qt.AlignmentFlag.AlignCenter)

        self.preview_grid = PreviewGrid()
        self.workspace_stack.addWidget(drop_card)
        self.workspace_stack.addWidget(self.preview_grid)
        lay.addWidget(self.workspace_stack, stretch=1)
        return box

    def _build_footer(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("footerBar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(12)
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.status_label = QLabel("Hazır.")
        self.status_label.setObjectName("mutedLabel")
        lay.addWidget(self.progress_bar, stretch=1)
        lay.addWidget(self.status_label)
        return bar

    def _connect_signals(self) -> None:
        self.btn_theme.clicked.connect(self.toggle_theme)
        self.btn_profiles.clicked.connect(self._on_manage_profiles)
        self.btn_add_files.clicked.connect(self._on_add_files)
        self.btn_add_dir.clicked.connect(self._on_add_dir)
        self.btn_start.clicked.connect(self.start_processing)
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_save.clicked.connect(self._on_save_all)
        self.btn_clear.clicked.connect(self._on_clear)
        self.btn_reset_adj.clicked.connect(self.reset_adjustments)
        self.btn_wm_logo.clicked.connect(self._on_pick_wm_logo)
        self.btn_wm_clear.clicked.connect(self._on_clear_wm_logo)
        self.btn_load_list.clicked.connect(self._on_load_class_list)
        self.btn_export_zip.clicked.connect(self._on_export_zip)
        self.btn_export_pdf.clicked.connect(self._on_export_pdf)
        self.filter_warn_check.toggled.connect(self.preview_grid.set_filter_warnings_only)
        self.rename_mode_combo.currentIndexChanged.connect(
            lambda: self.prefix_edit.setEnabled(self.rename_mode_combo.currentData() == "sequence")
        )
        self.preview_grid.card_clicked.connect(self._on_card_clicked)
        self.preview_grid.compare_requested.connect(self._on_compare_card)
        self.preview_grid.rotate_requested.connect(self._on_rotate_card)
        self.preview_grid.remove_requested.connect(self._on_remove_card)

    def _restore_settings(self) -> None:
        idx_p = self.profile_combo.findData(self._app_settings.last_profile_id)
        if idx_p >= 0:
            self.profile_combo.setCurrentIndex(idx_p)
        idx_r = self.rename_mode_combo.findData(self._app_settings.last_rename_mode)
        if idx_r >= 0:
            self.rename_mode_combo.setCurrentIndex(idx_r)

    def _save_settings(self) -> None:
        self._app_settings.dark_mode = self._dark_mode
        self._app_settings.last_profile_id = str(self.profile_combo.currentData() or "eokul_standart")
        self._app_settings.last_rename_mode = str(self.rename_mode_combo.currentData() or "filename")
        self.settings_manager.save(self._app_settings)

    def closeEvent(self, event: QCloseEvent | None) -> None:
        self._save_settings()
        super().closeEvent(event)

    def toggle_theme(self) -> None:
        """Açık ve Koyu tema arasında geçiş yapar."""
        self._dark_mode = not self._dark_mode
        self.btn_theme.setText("Açık Tema" if self._dark_mode else "Koyu Tema")
        qss = get_stylesheet(dark=self._dark_mode)
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(qss)
        else:
            self.setStyleSheet(qss)

    def reset_adjustments(self) -> None:
        """Tüm görüntü düzenleme ve filigran ayarlarını sıfırlar."""
        self.rotate_combo.setCurrentIndex(0)
        self.brightness_spin.setValue(0)
        self.contrast_spin.setValue(0)
        self.enhance_check.setChecked(False)
        self.grayscale_check.setChecked(False)
        self.whiten_bg_check.setChecked(False)
        self.format_combo.setCurrentIndex(0)
        self.crop_mode_combo.setCurrentIndex(0)
        self.watermark_text_edit.clear()
        self.watermark_pos_combo.setCurrentIndex(0)
        self._on_clear_wm_logo()

    def _load_profiles(self) -> None:
        current_id = self.profile_combo.currentData()
        self.profile_combo.clear()
        for p in self.profile_manager.list_profiles():
            self.profile_combo.addItem(f"{p.name} ({p.width}×{p.height} • {p.max_kb} KB • {p.output_format})", p.id)
        if current_id:
            idx = self.profile_combo.findData(current_id)
            if idx >= 0:
                self.profile_combo.setCurrentIndex(idx)

    def _current_adjustments(self) -> Adjustments:
        return Adjustments(
            brightness=1.0 + self.brightness_spin.value() / 100.0,
            contrast=1.0 + self.contrast_spin.value() / 100.0,
            grayscale=self.grayscale_check.isChecked(),
            rotate_deg=self.rotate_combo.currentData(),
            auto_enhance=self.enhance_check.isChecked(),
            watermark_text=self.watermark_text_edit.text(),
            watermark_logo=self.wm_logo_path,
            watermark_pos=self.watermark_pos_combo.currentData(),
            whiten_bg=self.whiten_bg_check.isChecked(),
        )

    def _on_pick_wm_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Filigran Logosu Seç", "", "PNG / Görsel (*.png *.jpg *.webp)")
        if path:
            self.wm_logo_path = Path(path)
            self.wm_logo_lbl.setText(self.wm_logo_path.name)

    def _on_clear_wm_logo(self) -> None:
        self.wm_logo_path = None
        self.wm_logo_lbl.setText("Logo seçilmedi")

    def _on_manage_profiles(self) -> None:
        ProfileDialog(self.profile_manager, self).exec()
        self._load_profiles()

    def add_paths(self, paths: list[Path]) -> int:
        existing = {p.resolve() for p in self.source_paths}
        added = 0
        for p in paths:
            candidates = sorted(p.rglob("*")) if p.is_dir() else [p]
            for item in candidates:
                if item.is_file() and item.suffix.lower() in SUPPORTED_EXTS and item.resolve() not in existing:
                    existing.add(item.resolve())
                    self.source_paths.append(item)
                    added += 1
        self.drop_count_lbl.setText(f"{len(self.source_paths)} fotoğraf işlenmeye hazır — 'İşlemi Başlat' butonuna basın")
        self.status_label.setText(f"Toplam {len(self.source_paths)} fotoğraf yüklendi.")
        return added

    def dragEnterEvent(self, event: QDragEnterEvent | None) -> None:
        if event and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent | None) -> None:
        if event and event.mimeData().hasUrls():
            self.add_paths([Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()])

    def _on_add_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Fotoğraf Seç", "", "Görseller (*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff)")
        if files:
            self.add_paths([Path(f) for f in files])

    def _on_add_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Klasör Seç")
        if folder:
            self.add_paths([Path(folder)])

    def _set_busy(self, busy: bool) -> None:
        for w in (self.btn_add_files, self.btn_add_dir, self.btn_start, self.btn_save, self.btn_clear, self.btn_load_list, self.btn_profiles, self.btn_export_zip, self.btn_export_pdf):
            w.setEnabled(not busy)
        self.btn_stop.setEnabled(busy)

    def start_processing(self) -> None:
        if not self.source_paths or (self._worker and self._worker.isRunning()):
            return
        profile = self.profile_manager.get_profile(self.profile_combo.currentData())
        self.results.clear()
        self.preview_grid.clear_cards()
        self.workspace_stack.setCurrentIndex(1)
        self.progress_bar.setMaximum(len(self.source_paths))
        self.progress_bar.setValue(0)
        self._set_busy(True)

        self._worker = ProcessWorker(
            self.processor, list(self.source_paths), profile, self._current_adjustments(),
            self.format_combo.currentData(), self.crop_mode_combo.currentData(), self._extra_rotations,
        )
        self._worker.item_done.connect(self._on_item_done)
        self._worker.progress.connect(lambda d, _t: self.progress_bar.setValue(d))
        self._worker.error_occurred.connect(lambda msg: self.status_label.setText(f"Hata: {msg}"))
        self._worker.finished_all.connect(self._on_finished_all)
        self._worker.start()

    def _on_stop(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self.status_label.setText("İşlem durduruluyor...")

    def _on_item_done(self, _idx: int, result: ProcessResult) -> None:
        card_idx = len(self.results)
        self.results.append(result)
        self.preview_grid.add_card(card_idx, result)

    def _on_finished_all(self, count: int) -> None:
        self._set_busy(False)
        warn_count = sum(1 for r in self.results if r.warning)
        self.status_label.setText(f"Tamamlandı: {count}/{len(self.source_paths)} işlendi ({warn_count} uyarı).")

    def _on_load_class_list(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Sınıf Listesi Seç", "", "Sınıf Listesi (*.csv *.txt *.tsv)")
        if not path:
            return
        try:
            entries = load_class_list(Path(path))
        except Exception as exc:
            QMessageBox.warning(self, "Liste Hatası", f"Sınıf listesi okunamadı:\n{exc}")
            return
        self.class_list = entries
        self.list_status_lbl.setText(f"{len(entries)} öğrenci yüklendi")

    def _on_card_clicked(self, index: int) -> None:
        if not (0 <= index < len(self.results)) or (self._worker and self._worker.isRunning()):
            return
        res = self.results[index]
        profile = self.profile_manager.get_profile(self.profile_combo.currentData())
        dlg = CropDialog(res.source_path, profile, res.crop_box, self)
        if dlg.exec():
            adj = self._current_adjustments()
            extra = self._extra_rotations.get(res.source_path, 0)
            if extra:
                adj = replace(adj, rotate_deg=(adj.rotate_deg + extra) % 360)
            updated = self.processor.process_image(
                res.source_path, profile, manual_crop=dlg.selected_crop_box(), adjustments=adj,
                format_override=self.format_combo.currentData(), crop_mode_override=self.crop_mode_combo.currentData(),
            )
            self.results[index] = updated
            self.preview_grid.update_card(index, updated)
            self.status_label.setText(f"{res.source_path.name} manuel olarak yeniden kırpıldı.")

    def _on_compare_card(self, index: int) -> None:
        if 0 <= index < len(self.results):
            CompareDialog(self.results[index], self).exec()

    def _on_rotate_card(self, index: int) -> None:
        if not (0 <= index < len(self.results)) or (self._worker and self._worker.isRunning()):
            return
        res = self.results[index]
        extra = (self._extra_rotations.get(res.source_path, 0) + 90) % 360
        self._extra_rotations[res.source_path] = extra
        adj = self._current_adjustments()
        adj = replace(adj, rotate_deg=(adj.rotate_deg + extra) % 360)
        profile = self.profile_manager.get_profile(self.profile_combo.currentData())
        updated = self.processor.process_image(
            res.source_path, profile, adjustments=adj,
            format_override=self.format_combo.currentData(), crop_mode_override=self.crop_mode_combo.currentData(),
        )
        self.results[index] = updated
        self.preview_grid.update_card(index, updated)
        self.status_label.setText(f"{res.source_path.name} döndürüldü.")

    def _on_remove_card(self, index: int) -> None:
        if not (0 <= index < len(self.results)) or (self._worker and self._worker.isRunning()):
            return
        removed = self.results.pop(index)
        if removed.source_path in self.source_paths:
            self.source_paths.remove(removed.source_path)
        self._extra_rotations.pop(removed.source_path, None)
        if self.results:
            self.preview_grid.rebuild(self.results)
        else:
            self.preview_grid.clear_cards()
            self.workspace_stack.setCurrentIndex(0)
        self.status_label.setText(f"{removed.source_path.name} listeden kaldırıldı.")

    def _prepare_rename_plan(self):
        if not self.results:
            QMessageBox.information(self, "Bilgi", "Kaydedilecek işlenmiş fotoğraf yok.")
            return None
        mode = self.rename_mode_combo.currentData()
        if mode in {"order", "name_match"} and not self.class_list:
            QMessageBox.warning(self, "Liste Gerekli", "Bu isimlendirme modu için önce bir sınıf listesi yükleyin.")
            return None
        ext = FORMAT_EXTENSIONS.get(self.results[0].output_format, ".jpg")
        return build_rename_plan([r.source_path for r in self.results], self.class_list, mode=mode, extension=ext, prefix=self.prefix_edit.text())

    def _on_save_all(self) -> None:
        plan = self._prepare_rename_plan()
        if plan is None:
            return
        target_dir = QFileDialog.getExistingDirectory(self, "Kayıt Klasörü Seç", self._app_settings.last_save_dir)
        if not target_dir:
            return
        out_root = Path(target_dir)
        self._app_settings.last_save_dir = str(out_root)
        count = export_to_folder(self.results, plan, out_root, preserve_tree=self.preserve_tree_check.isChecked())
        warnings = sum(1 for item in plan if item.warning)
        msg = f"{count} fotoğraf '{out_root}' klasörüne kaydedildi."
        if warnings:
            msg += f"\n({warnings} dosyada isimlendirme uyarısı/çakışma düzeltmesi uygulandı.)"
        QMessageBox.information(self, "Başarılı", msg)

    def _on_export_zip(self) -> None:
        plan = self._prepare_rename_plan()
        if plan is None:
            return
        default_zip = str(Path(self._app_settings.last_save_dir or ".") / "eokul_foto_cikti.zip")
        zip_file, _ = QFileDialog.getSaveFileName(self, "ZIP Arşivi Kaydet", default_zip, "ZIP Arşivi (*.zip)")
        if not zip_file:
            return
        count = export_to_zip(self.results, plan, Path(zip_file), preserve_tree=self.preserve_tree_check.isChecked())
        QMessageBox.information(self, "Başarılı", f"{count} fotoğraf ZIP arşivine kaydedildi:\n{zip_file}")

    def _on_export_pdf(self) -> None:
        plan = self._prepare_rename_plan()
        if plan is None:
            return
        default_pdf = str(Path(self._app_settings.last_save_dir or ".") / "sinif_albumu.pdf")
        pdf_file, _ = QFileDialog.getSaveFileName(self, "A4 PDF Albüm Kaydet", default_pdf, "PDF Belgesi (*.pdf)")
        if not pdf_file:
            return
        captions = [Path(item.target_name).stem for item in plan]
        export_contact_sheet_pdf(self.results, captions, Path(pdf_file))
        QMessageBox.information(self, "Başarılı", f"A4 PDF albüm oluşturuldu:\n{pdf_file}")

    def _on_clear(self) -> None:
        self.source_paths.clear()
        self.results.clear()
        self._extra_rotations.clear()
        self.preview_grid.clear_cards()
        self.workspace_stack.setCurrentIndex(0)
        self.drop_count_lbl.setText("Henüz fotoğraf yüklenmedi — Dosya Ekle veya sürükle-bırak kullanın")
        self.progress_bar.setValue(0)
        self.status_label.setText("Temizlendi.")
