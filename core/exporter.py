"""Klasör ağacı, ZIP arşivi ve A4 PDF albüm dışa aktarma modülü."""

from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

from core.processor import ProcessResult
from core.profiles import FORMAT_EXTENSIONS
from core.renamer import RenameItem


def _compute_common_root(paths: list[Path]) -> Optional[Path]:
    if not paths:
        return None
    try:
        common = os.path.commonpath([str(p.resolve().parent) for p in paths])
        return Path(common)
    except ValueError:
        return None


def _resolve_rel_path(
    res: ProcessResult,
    item: RenameItem,
    preserve_tree: bool,
    common_root: Optional[Path],
) -> Path:
    ext = FORMAT_EXTENSIONS.get(res.output_format, ".jpg")
    filename = f"{Path(item.target_name).stem}{ext}"
    if preserve_tree and common_root is not None:
        try:
            rel_parent = res.source_path.resolve().parent.relative_to(common_root.resolve())
            if str(rel_parent) != ".":
                return rel_parent / filename
        except ValueError:
            pass
    return Path(filename)


def export_to_folder(
    results: list[ProcessResult],
    plan: list[RenameItem],
    output_dir: Path,
    preserve_tree: bool = False,
    common_root: Optional[Path] = None,
) -> int:
    """İşlenmiş fotoğrafları hedef klasöre (isteğe bağlı alt klasör yapısıyla) yazar."""
    root = common_root or (_compute_common_root([r.source_path for r in results]) if preserve_tree else None)
    count = 0
    for res, item in zip(results, plan):
        rel = _resolve_rel_path(res, item, preserve_tree, root)
        target = output_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(res.output_bytes)
        count += 1
    return count


def export_to_zip(
    results: list[ProcessResult],
    plan: list[RenameItem],
    zip_path: Path,
    preserve_tree: bool = False,
    common_root: Optional[Path] = None,
) -> int:
    """İşlenmiş fotoğrafları tek bir ZIP arşivine yazar."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    root = common_root or (_compute_common_root([r.source_path for r in results]) if preserve_tree else None)
    count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for res, item in zip(results, plan):
            rel = _resolve_rel_path(res, item, preserve_tree, root)
            zf.writestr(rel.as_posix(), res.output_bytes)
            count += 1
    return count


def export_contact_sheet_pdf(
    results: list[ProcessResult],
    captions: list[str],
    pdf_path: Path,
    title: str = "eOkul-Foto Albüm",
    cols: int = 5,
    rows: int = 6,
) -> Path:
    """İşlenmiş fotoğraflardan A4 boyutunda çok sayfalı PDF albüm üretir."""
    if not results:
        raise ValueError("PDF oluşturmak için en az bir fotoğraf gereklidir.")

    page_w, page_h = 1240, 1754  # A4 @ 150 DPI
    margin_x, margin_top, margin_bottom = 60, 110, 60
    cell_w = (page_w - 2 * margin_x) // cols
    cell_h = (page_h - margin_top - margin_bottom) // rows
    per_page = cols * rows
    font = ImageFont.load_default()
    pages: list[Image.Image] = []

    for start in range(0, len(results), per_page):
        page = Image.new("RGB", (page_w, page_h), "#ffffff")
        draw = ImageDraw.Draw(page)
        page_no = (start // per_page) + 1
        draw.text((margin_x, 42), f"{title}  •  Sayfa {page_no}", fill="#1e293b", font=font)
        draw.line([(margin_x, 76), (page_w - margin_x, 76)], fill="#cbd5e1", width=2)

        for idx, (res, cap) in enumerate(zip(results[start:start + per_page], captions[start:start + per_page])):
            r, c = divmod(idx, cols)
            x0 = margin_x + c * cell_w + 10
            y0 = margin_top + r * cell_h + 6
            box_w = cell_w - 20
            box_h = cell_h - 38

            with Image.open(io.BytesIO(res.output_bytes)) as raw_thumb:
                thumb = raw_thumb.convert("RGB")
                thumb.thumbnail((box_w, box_h), Image.Resampling.LANCZOS)
                tx = x0 + (box_w - thumb.width) // 2
                ty = y0 + (box_h - thumb.height) // 2
                page.paste(thumb, (tx, ty))
                draw.rectangle([tx - 1, ty - 1, tx + thumb.width, ty + thumb.height], outline="#cbd5e1", width=1)

            short_cap = cap if len(cap) <= 22 else f"{cap[:19]}..."
            draw.text((x0 + 2, y0 + box_h + 6), short_cap, fill="#334155", font=font)

        pages.append(page)

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(
        pdf_path,
        format="PDF",
        resolution=150.0,
        save_all=True,
        append_images=pages[1:],
    )
    return pdf_path
