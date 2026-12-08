"""Uygulama ayarlarını JSON dosyasında kalıcı olarak saklar."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional


@dataclass
class AppSettings:
    """Kullanıcının son tercihlerini tutar."""

    dark_mode: bool = False
    last_profile_id: str = "eokul_standart"
    last_save_dir: str = ""
    last_rename_mode: str = "filename"


class SettingsManager:
    """AppSettings okuma ve yazma yöneticisi."""

    def __init__(self, config_path: Optional[Path] = None) -> None:
        self.config_path = config_path or (
            Path.home() / ".config" / "eokul-foto" / "settings.json"
        )

    def load(self) -> AppSettings:
        """Kayıtlı ayarları okur; hata veya eksik dosya durumunda varsayılanı döndürür."""
        if not self.config_path.exists():
            return AppSettings()
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return AppSettings()
        if not isinstance(data, dict):
            return AppSettings()
        return AppSettings(
            dark_mode=bool(data.get("dark_mode", False)),
            last_profile_id=str(data.get("last_profile_id", "eokul_standart")),
            last_save_dir=str(data.get("last_save_dir", "")),
            last_rename_mode=str(data.get("last_rename_mode", "filename")),
        )

    def save(self, settings: AppSettings) -> None:
        """Ayarları UTF-8 JSON olarak kaydeder."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(
            json.dumps(asdict(settings), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
