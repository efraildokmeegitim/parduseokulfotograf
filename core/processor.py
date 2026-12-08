"""Çevrimdışı yüz algılama, genel kırpma/ölçekleme, renk ayarı ve format dönüştürme motoru."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

from core.profiles import PhotoProfile


@dataclass(frozen=True)
class Adjustments:
    """Genel amaçlı parlaklık, kontrast, döndürme ve siyah-beyaz ayarları."""

    brightness: float = 1.0
    contrast: float = 1.0
    grayscale: bool = False
    rotate_deg: int = 0
    auto_enhance: bool = False
    watermark_text: str = ""
    watermark_logo: Optional[Path] = None
    watermark_pos: str = "br"
    watermark_opacity: float = 0.65
    whiten_bg: bool = False


@dataclass
class ProcessResult:
    """Tek bir fotoğrafın işlenme sonucunu taşır."""

    source_path: Path
    output_bytes: bytes
    width: int
    height: int
    size_kb: float
    quality: int
    face_detected: bool
    crop_box: tuple[int, int, int, int]
    warning: str = ""
    output_format: str = "JPEG"
    crop_mode: str = "face"


class PhotoProcessor:
    """OpenCV Haar Cascade ve Pillow tabanlı fotoğraf işleyici."""

    def __init__(self) -> None:
        cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        cascade = cv2.CascadeClassifier(str(cascade_path))
        if cascade.empty() and cascade_path.exists():
            xml_text = cascade_path.read_text(encoding="utf-8")
            fs = cv2.FileStorage(xml_text, cv2.FILE_STORAGE_READ | cv2.FILE_STORAGE_MEMORY)
            cascade = cv2.CascadeClassifier()
            cascade.read(fs.getFirstTopLevelNode())
            fs.release()
        self._face_cascade = cascade
        if self._face_cascade.empty():
            raise RuntimeError(f"Haar Cascade dosyası yüklenemedi: {cascade_path}")

    @staticmethod
    def load_image(path: Path) -> Image.Image:
        """Görseli EXIF yönlendirmesini düzelterek RGB modunda yükler."""
        with Image.open(path) as raw:
            return ImageOps.exif_transpose(raw).convert("RGB")

    def detect_largest_face(self, img: Image.Image) -> Optional[tuple[int, int, int, int]]:
        """Görseldeki en büyük yüzü (x, y, w, h) olarak döndürür."""
        gray = cv2.equalizeHist(cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY))
        faces = self._face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
        if len(faces) == 0:
            return None
        x, y, w, h = max(faces, key=lambda rect: int(rect[2]) * int(rect[3]))
        return int(x), int(y), int(w), int(h)

    @staticmethod
    def compute_crop_box(
        img_size: tuple[int, int],
        target_ratio: float,
        face_rect: Optional[tuple[int, int, int, int]],
    ) -> tuple[int, int, int, int]:
        """Hedef en-boy oranına uygun kırpma kutusunu (left, top, right, bottom) hesaplar."""
        img_w, img_h = img_size
        if face_rect is not None:
            fx, fy, fw, fh = face_rect
            crop_h = fh / 0.45
            crop_w = crop_h * target_ratio
            if crop_w > img_w or crop_h > img_h:
                scale = min(img_w / crop_w, img_h / crop_h)
                crop_w, crop_h = crop_w * scale, crop_h * scale
            left = max(0.0, min(fx + fw / 2.0 - crop_w / 2.0, img_w - crop_w))
            top = max(0.0, min(fy - 0.45 * fh, img_h - crop_h))
        else:
            if img_w / img_h >= target_ratio:
                crop_h, crop_w = float(img_h), float(img_h) * target_ratio
            else:
                crop_w, crop_h = float(img_w), float(img_w) / target_ratio
            left = (img_w - crop_w) / 2.0
            top = (img_h - crop_h) * 0.25

        l_int, t_int = max(0, int(round(left))), max(0, int(round(top)))
        r_int = min(img_w, max(l_int + 1, int(round(left + crop_w))))
        b_int = min(img_h, max(t_int + 1, int(round(top + crop_h))))
        return l_int, t_int, r_int, b_int

    @staticmethod
    def _whiten_background(img: Image.Image) -> Image.Image:
        """OpenCV GrabCut ile portre arka planını yumuşak geçişle beyaza çevirir."""
        if img.width < 40 or img.height < 40:
            return img
        try:
            arr = np.array(img)
            mask = np.zeros(arr.shape[:2], np.uint8)
            bg_model = np.zeros((1, 65), np.float64)
            fg_model = np.zeros((1, 65), np.float64)
            rect = (
                max(1, int(img.width * 0.12)),
                max(1, int(img.height * 0.06)),
                max(10, int(img.width * 0.76)),
                max(10, int(img.height * 0.92)),
            )
            cv2.grabCut(arr, mask, rect, bg_model, fg_model, 3, cv2.GC_INIT_WITH_RECT)
            fg_mask = np.where((mask == 2) | (mask == 0), 0.0, 1.0).astype(np.float32)
            fg_mask = cv2.GaussianBlur(fg_mask, (7, 7), 0)[:, :, None]
            blended = (arr.astype(np.float32) * fg_mask + 255.0 * (1.0 - fg_mask)).clip(0, 255).astype(np.uint8)
            return Image.fromarray(blended, mode="RGB")
        except Exception:
            return img

    @staticmethod
    def _place_box(box_w: int, box_h: int, canvas_w: int, canvas_h: int, pos: str) -> tuple[int, int]:
        pad = max(6, min(canvas_w, canvas_h) // 30)
        if pos == "tl":
            return pad, pad
        if pos == "tr":
            return max(0, canvas_w - box_w - pad), pad
        if pos == "bl":
            return pad, max(0, canvas_h - box_h - pad)
        if pos == "center":
            return max(0, (canvas_w - box_w) // 2), max(0, (canvas_h - box_h) // 2)
        return max(0, canvas_w - box_w - pad), max(0, canvas_h - box_h - pad)

    @classmethod
    def _apply_watermark(cls, img: Image.Image, adj: Adjustments) -> Image.Image:
        """Görsele yarı saydam metin ve/veya PNG logo filigranı ekler."""
        base = img.convert("RGBA")
        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        alpha = max(15, min(255, int(adj.watermark_opacity * 255)))

        if adj.watermark_logo and adj.watermark_logo.exists():
            try:
                with Image.open(adj.watermark_logo) as raw_logo:
                    logo = raw_logo.convert("RGBA")
                    max_side = max(24, min(base.width, base.height) // 4)
                    logo.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
                    r, g, b, a = logo.split()
                    a = a.point(lambda px: (px * alpha) // 255)
                    logo = Image.merge("RGBA", (r, g, b, a))
                    lx, ly = cls._place_box(logo.width, logo.height, base.width, base.height, adj.watermark_pos)
                    overlay.paste(logo, (lx, ly), logo)
            except Exception:
                pass

        text = adj.watermark_text.strip()
        if text:
            draw = ImageDraw.Draw(overlay)
            font = ImageFont.load_default()
            bbox = draw.textbbox((0, 0), text, font=font)
            tw, th = bbox[2] - bbox[0] + 12, bbox[3] - bbox[1] + 8
            tx, ty = cls._place_box(tw, th, base.width, base.height, adj.watermark_pos)
            draw.rounded_rectangle([tx, ty, tx + tw, ty + th], radius=4, fill=(15, 23, 42, int(alpha * 0.65)))
            draw.text((tx + 6, ty + 4), text, fill=(255, 255, 255, alpha), font=font)

        return Image.alpha_composite(base, overlay).convert("RGB")

    @classmethod
    def apply_adjustments(cls, img: Image.Image, adj: Adjustments) -> Image.Image:
        """Arka plan, ışık, kontrast, siyah-beyaz ve filigran işlemlerini uygular."""
        out = cls._whiten_background(img) if adj.whiten_bg else img
        if adj.auto_enhance:
            out = ImageEnhance.Sharpness(ImageOps.autocontrast(out, cutoff=1)).enhance(1.08)
        if abs(adj.brightness - 1.0) > 1e-3:
            out = ImageEnhance.Brightness(out).enhance(adj.brightness)
        if abs(adj.contrast - 1.0) > 1e-3:
            out = ImageEnhance.Contrast(out).enhance(adj.contrast)
        if adj.grayscale:
            out = out.convert("L").convert("RGB")
        if adj.watermark_text.strip() or (adj.watermark_logo and adj.watermark_logo.exists()):
            out = cls._apply_watermark(out, adj)
        return out

    @staticmethod
    def _encode(img: Image.Image, fmt: str, quality: int, dpi: int) -> bytes:
        buf = io.BytesIO()
        if fmt == "PNG":
            img.save(buf, format="PNG", optimize=True, compress_level=9, dpi=(dpi, dpi))
        elif fmt == "WEBP":
            img.save(buf, format="WEBP", quality=quality, method=4)
        else:
            img.save(buf, format="JPEG", quality=quality, optimize=True, dpi=(dpi, dpi), subsampling="4:2:0")
        return buf.getvalue()

    def compress_to_format(self, img: Image.Image, output_format: str, max_kb: int, dpi: int = 300) -> tuple[bytes, int]:
        """İkili arama ile hedef KB sınırına uygun sıkıştırma uygular."""
        fmt = output_format.upper()
        if fmt == "PNG":
            return self._encode(img, "PNG", 100, dpi), 100
        limit_bytes = max_kb * 1024
        low, high, best_bytes, best_q = 20, 95, None, 20
        while low <= high:
            mid = (low + high) // 2
            candidate = self._encode(img, fmt, mid, dpi)
            if len(candidate) <= limit_bytes:
                best_bytes, best_q, low = candidate, mid, mid + 1
            else:
                high = mid - 1
        return (best_bytes, best_q) if best_bytes is not None else (self._encode(img, fmt, 20, dpi), 20)

    def process_image(
        self,
        source_path: Path,
        profile: PhotoProfile,
        manual_crop: Optional[tuple[int, int, int, int]] = None,
        auto_enhance: bool = False,
        adjustments: Optional[Adjustments] = None,
        format_override: Optional[str] = None,
        crop_mode_override: Optional[str] = None,
    ) -> ProcessResult:
        """Görseli okul veya genel amaçlı profil kurallarına göre işler."""
        adj = adjustments or Adjustments(auto_enhance=auto_enhance)
        img = self.load_image(source_path)
        if adj.rotate_deg % 360 != 0:
            img = img.rotate(-adj.rotate_deg, expand=True)

        fmt = (format_override or profile.output_format).upper()
        crop_mode = crop_mode_override or profile.crop_mode
        warnings: list[str] = []

        if manual_crop is not None:
            l, t, r, b = manual_crop
            crop_box = (max(0, min(l, img.width - 1)), max(0, min(t, img.height - 1)), max(1, min(r, img.width)), max(1, min(b, img.height)))
            face_detected = True
            resized = img.crop(crop_box).resize((profile.width, profile.height), Image.Resampling.LANCZOS)
        elif crop_mode == "fit":
            crop_box = (0, 0, img.width, img.height)
            face_detected = True
            resized = ImageOps.contain(img, (profile.width, profile.height), Image.Resampling.LANCZOS)
        elif crop_mode == "center":
            crop_box = self.compute_crop_box(img.size, profile.aspect_ratio, None)
            face_detected = True
            resized = img.crop(crop_box).resize((profile.width, profile.height), Image.Resampling.LANCZOS)
        else:
            face_rect = self.detect_largest_face(img)
            face_detected = face_rect is not None
            crop_box = self.compute_crop_box(img.size, profile.aspect_ratio, face_rect)
            if not face_detected:
                warnings.append("Yüz bulunamadı (otomatik merkez kırpma)")
            resized = img.crop(crop_box).resize((profile.width, profile.height), Image.Resampling.LANCZOS)

        adjusted = self.apply_adjustments(resized, adj)
        output_bytes, quality = self.compress_to_format(adjusted, fmt, profile.max_kb, profile.dpi)
        size_kb = round(len(output_bytes) / 1024.0, 2)
        if size_kb > profile.max_kb:
            warnings.append(f"Boyut sınırı aşıldı ({size_kb:.1f} KB > {profile.max_kb} KB)")

        return ProcessResult(
            source_path=source_path,
            output_bytes=output_bytes,
            width=adjusted.width,
            height=adjusted.height,
            size_kb=size_kb,
            quality=quality,
            face_detected=face_detected,
            crop_box=crop_box,
            warning=" | ".join(warnings),
            output_format=fmt,
            crop_mode=crop_mode,
        )

    @staticmethod
    def save_result(result: ProcessResult, target_path: Path) -> Path:
        """İşlenmiş görsel baytlarını hedef dosya yoluna yazar."""
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(result.output_bytes)
        return target_path
