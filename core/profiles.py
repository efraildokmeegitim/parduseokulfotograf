"""Fotoğraf profilleri ve JSON tabanlı özel profil yönetimi."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

VALID_FORMATS = {"JPEG", "PNG", "WEBP"}
VALID_CROP_MODES = {"face", "center", "fit"}
FORMAT_EXTENSIONS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


@dataclass(frozen=True)
class PhotoProfile:
    """Fotoğraf boyutlandırma, format, kırpma ve sıkıştırma profili."""

    id: str
    name: str
    width: int
    height: int
    max_kb: int
    dpi: int = 300
    is_custom: bool = False
    output_format: str = "JPEG"
    crop_mode: str = "face"

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("Profil adı boş olamaz.")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("Genişlik ve yükseklik 0'dan büyük olmalıdır.")
        if self.max_kb <= 0 or self.dpi <= 0:
            raise ValueError("Maksimum KB ve DPI değerleri 0'dan büyük olmalıdır.")
        fmt = self.output_format.upper()
        if fmt not in VALID_FORMATS:
            raise ValueError(f"Desteklenmeyen format: {self.output_format}")
        if self.crop_mode not in VALID_CROP_MODES:
            raise ValueError(f"Desteklenmeyen kırpma modu: {self.crop_mode}")
        object.__setattr__(self, "output_format", fmt)

    @property
    def aspect_ratio(self) -> float:
        """Hedef en/boy oranını döndürür."""
        return self.width / self.height

    @property
    def file_extension(self) -> str:
        """Profil çıkış formatına uygun dosya uzantısını döndürür."""
        return FORMAT_EXTENSIONS[self.output_format]

    def to_dict(self) -> dict:
        """Profili JSON serileştirilebilir sözlüğe dönüştürür."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> PhotoProfile:
        """Sözlükten PhotoProfile örneği oluşturur (geriye dönük uyumlu)."""
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            width=int(data["width"]),
            height=int(data["height"]),
            max_kb=int(data["max_kb"]),
            dpi=int(data.get("dpi", 300)),
            is_custom=bool(data.get("is_custom", True)),
            output_format=str(data.get("output_format", "JPEG")),
            crop_mode=str(data.get("crop_mode", "face")),
        )


DEFAULT_PROFILES: tuple[PhotoProfile, ...] = (
    PhotoProfile("eokul_standart", "e-Okul Öğrenci (Standart)", 133, 171, 20, 300, False, "JPEG", "face"),
    PhotoProfile("mebbis_personel", "MEBBİS Personel", 133, 171, 30, 300, False, "JPEG", "face"),
    PhotoProfile("eokul_klasik", "e-Okul Klasik (Küçük)", 105, 120, 15, 300, False, "JPEG", "face"),
    PhotoProfile("vesikalik_bio", "Vesikalık / Biyometrik (50×60 mm)", 591, 709, 250, 300, False, "JPEG", "face"),
    PhotoProfile("web_hd", "Web / Sunum (1280×720, Oranı Koru)", 1280, 720, 300, 96, False, "JPEG", "fit"),
    PhotoProfile("sosyal_kare", "Kare Paylaşım (1080×1080)", 1080, 1080, 400, 96, False, "JPEG", "center"),
    PhotoProfile("belge_webp", "Belge / E-Posta (1600×1600, WebP)", 1600, 1600, 250, 150, False, "WEBP", "fit"),
)


class ProfileManager:
    """Varsayılan ve kullanıcı tanımlı profilleri yönetir."""

    def __init__(self, config_path: Optional[Path] = None) -> None:
        self.config_path = config_path or (Path.home() / ".config" / "eokul-foto" / "profiles.json")
        self._custom_profiles: list[PhotoProfile] = self._load_custom_profiles()

    def _load_custom_profiles(self) -> list[PhotoProfile]:
        if not self.config_path.exists():
            return []
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(raw, list):
            return []
        profiles: list[PhotoProfile] = []
        for item in raw:
            if isinstance(item, dict):
                try:
                    profiles.append(PhotoProfile.from_dict({**item, "is_custom": True}))
                except (KeyError, TypeError, ValueError):
                    continue
        return profiles

    def _save_custom_profiles(self) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [p.to_dict() for p in self._custom_profiles]
        self.config_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def list_profiles(self) -> list[PhotoProfile]:
        """Varsayılan ve özel tüm profilleri sıralı döndürür."""
        return [*DEFAULT_PROFILES, *self._custom_profiles]

    def get_profile(self, profile_id: str) -> PhotoProfile:
        """Kimliğe göre profili döndürür; bulunamazsa KeyError fırlatır."""
        for profile in self.list_profiles():
            if profile.id == profile_id:
                return profile
        raise KeyError(f"Profil bulunamadı: {profile_id}")

    def save_custom_profile(
        self,
        name: str,
        width: int,
        height: int,
        max_kb: int,
        dpi: int = 300,
        profile_id: Optional[str] = None,
        output_format: str = "JPEG",
        crop_mode: str = "face",
    ) -> PhotoProfile:
        """Yeni özel profil ekler veya mevcut özel profili günceller."""
        pid = profile_id or f"ozel_{uuid.uuid4().hex[:8]}"
        if any(p.id == pid for p in DEFAULT_PROFILES):
            raise ValueError("Varsayılan profillerin üzerine yazılamaz.")
        profile = PhotoProfile(
            id=pid,
            name=name.strip(),
            width=int(width),
            height=int(height),
            max_kb=int(max_kb),
            dpi=int(dpi),
            is_custom=True,
            output_format=output_format,
            crop_mode=crop_mode,
        )
        self._custom_profiles = [p for p in self._custom_profiles if p.id != pid]
        self._custom_profiles.append(profile)
        self._save_custom_profiles()
        return profile

    def delete_custom_profile(self, profile_id: str) -> bool:
        """Özel profili siler; silindiyse True döndürür."""
        before = len(self._custom_profiles)
        self._custom_profiles = [p for p in self._custom_profiles if p.id != profile_id]
        if len(self._custom_profiles) == before:
            return False
        self._save_custom_profiles()
        return True
