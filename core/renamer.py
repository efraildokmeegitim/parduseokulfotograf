"""Öğrenci numarası, sınıf listesi ve genel amaçlı toplu dosya isimlendirme motoru."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_TR_MAP = str.maketrans({
    "İ": "i", "I": "i", "ı": "i",
    "Ş": "s", "ş": "s",
    "Ğ": "g", "ğ": "g",
    "Ü": "u", "ü": "u",
    "Ö": "o", "ö": "o",
    "Ç": "c", "ç": "c",
})


@dataclass
class RenameItem:
    """Yeniden adlandırma planındaki tekil dosya eşleşmesi."""

    source_path: Path
    target_name: str
    student_no: str
    matched: bool
    warning: str = ""


def normalize_turkish(text: str) -> str:
    """Türkçe karakterleri ASCII karşılıklarına indirger ve sadeleştirir."""
    mapped = text.translate(_TR_MAP).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", mapped).split())


def extract_student_no(filename: str) -> Optional[str]:
    """Dosya adının kökünden ilk rakam grubunu ayıklar."""
    match = re.search(r"\d+", Path(filename).stem)
    return match.group(0) if match else None


def _read_text_with_fallback(list_path: Path) -> str:
    for encoding in ("utf-8-sig", "cp1254"):
        try:
            return list_path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return list_path.read_text(encoding="utf-8", errors="replace")


def load_class_list(list_path: Path) -> list[tuple[str, str]]:
    """CSV, TSV veya TXT sınıf listesini (ogrenci_no, ad_soyad) listesi olarak okur."""
    content = _read_text_with_fallback(list_path)
    entries: list[tuple[str, str]] = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        delimiter = next((d for d in (";", ",", "\t") if d in line), None)
        parts = [p.strip() for p in next(csv.reader([line], delimiter=delimiter)) if p.strip()] if delimiter else line.split()
        if not parts:
            continue
        no_match = re.search(r"\d+", parts[0])
        if not no_match:
            continue
        entries.append((no_match.group(0), " ".join(parts[1:]).strip()))
    return entries


def _unique_target_name(base_stem: str, used_names: set[str], ext: str = ".jpg") -> tuple[str, bool]:
    norm_ext = ext.lower() if ext.startswith(".") else f".{ext.lower()}"
    candidate = f"{base_stem}{norm_ext}"
    if candidate.lower() not in used_names:
        used_names.add(candidate.lower())
        return candidate, False

    idx = 1
    while True:
        candidate = f"{base_stem}_{idx}{norm_ext}"
        if candidate.lower() not in used_names:
            used_names.add(candidate.lower())
            return candidate, True
        idx += 1


def build_rename_plan(
    source_paths: list[Path],
    class_list: Optional[list[tuple[str, str]]] = None,
    mode: str = "filename",
    extension: str = ".jpg",
    prefix: str = "foto",
) -> list[RenameItem]:
    """Seçilen moda göre çakışmasız yeniden adlandırma planı üretir."""
    valid_modes = {"filename", "order", "name_match", "keep", "sequence"}
    if mode not in valid_modes:
        raise ValueError(f"Geçersiz isimlendirme modu: {mode}")

    entries = class_list or []
    clean_prefix = re.sub(r'[<>:"/\\|?*]+', "_", prefix.strip()) or "foto"
    used_names: set[str] = set()
    plan: list[RenameItem] = []

    for idx, src in enumerate(source_paths):
        student_no, matched, warnings = "", False, []
        if mode == "filename":
            extracted = extract_student_no(src.name)
            if extracted:
                student_no, matched = extracted, True
            else:
                warnings.append("Dosya adında numara bulunamadı")
        elif mode == "order":
            if idx < len(entries):
                student_no, matched = entries[idx][0], True
            else:
                warnings.append("Sınıf listesinde karşılık gelen satır yok")
        elif mode == "name_match":
            norm_stem, extracted = normalize_turkish(src.stem), extract_student_no(src.name)
            for no, full_name in entries:
                norm_name = normalize_turkish(full_name)
                if (extracted and extracted == no) or (norm_name and norm_name in norm_stem):
                    student_no, matched = no, True
                    break
            if not matched:
                warnings.append("Sınıf listesiyle eşleşmedi")
        elif mode == "keep":
            student_no, matched = src.stem, True
        elif mode == "sequence":
            student_no, matched = f"{clean_prefix}_{idx + 1:03d}", True

        base_stem = student_no if matched else src.stem
        target_name, collided = _unique_target_name(base_stem, used_names, extension)
        if collided:
            warnings.append("Çakışma nedeniyle otomatik son ek eklendi")

        plan.append(RenameItem(src, target_name, student_no, matched, " | ".join(warnings)))

    return plan
