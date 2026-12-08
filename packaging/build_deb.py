"""Platformdan bağımsız saf Python Debian (.deb) paket oluşturucu."""

from __future__ import annotations

import hashlib
import io
import tarfile
import time
from pathlib import Path

APP_NAME = "eokul-foto"
VERSION = "1.1.0"
ARCH = "all"


def _add_tar_bytes(tf: tarfile.TarFile, arcname: str, data: bytes, mode: int, mtime: int) -> None:
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    info.mode = mode
    info.mtime = mtime
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    tf.addfile(info, io.BytesIO(data))


def _ar_member(name: str, data: bytes, mtime: int) -> bytes:
    header = (
        f"{name:<16}"
        f"{mtime:<12}"
        f"{'0':<6}"
        f"{'0':<6}"
        f"{'100644':<8}"
        f"{len(data):<10}"
        "`\n"
    ).encode("ascii")
    assert len(header) == 60
    pad = b"\n" if len(data) % 2 == 1 else b""
    return header + data + pad


def build_deb(project_root: Path) -> Path:
    """Pardus/Debian uyumlu .deb paketini dist/ altında oluşturur."""
    mtime = int(time.time())
    dist_dir = project_root / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    deb_path = dist_dir / f"{APP_NAME}_{VERSION}_{ARCH}.deb"

    data_buf = io.BytesIO()
    md5_lines: list[str] = []
    total_bytes = 0

    with tarfile.open(fileobj=data_buf, mode="w:gz", format=tarfile.USTAR_FORMAT) as tf:
        def add_file(rel_target: str, content: bytes, mode: int = 0o644) -> None:
            nonlocal total_bytes
            arc = f"./{rel_target.lstrip('/')}"
            _add_tar_bytes(tf, arc, content, mode, mtime)
            digest = hashlib.md5(content).hexdigest()
            md5_lines.append(f"{digest}  {rel_target.lstrip('/')}")
            total_bytes += len(content)

        # Uygulama dosyaları
        for rel in ("main.py", "requirements.txt", "assets/icon.png"):
            src = project_root / rel
            add_file(f"opt/{APP_NAME}/{rel}", src.read_bytes(), 0o644)

        for folder in ("core", "ui"):
            for py_file in sorted((project_root / folder).glob("*.py")):
                add_file(f"opt/{APP_NAME}/{folder}/{py_file.name}", py_file.read_bytes(), 0o644)

        # İkon, çalıştırıcı ve masaüstü entegrasyonu
        add_file(
            f"usr/share/icons/hicolor/256x256/apps/{APP_NAME}.png",
            (project_root / "assets" / "icon.png").read_bytes(),
            0o644,
        )
        add_file(
            f"usr/bin/{APP_NAME}",
            f"#!/usr/bin/env bash\nexec python3 /opt/{APP_NAME}/main.py \"$@\"\n".encode("utf-8"),
            0o755,
        )
        add_file(
            f"usr/share/applications/{APP_NAME}.desktop",
            (
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=eOkul-Foto\n"
                "GenericName=Fotoğraf Boyutlandırma Aracı\n"
                "Comment=e-Okul ve MEBBİS uyumlu çevrimdışı fotoğraf boyutlandırma ve isimlendirme aracı\n"
                f"Exec=/usr/bin/{APP_NAME} %F\n"
                f"Icon={APP_NAME}\n"
                "Terminal=false\n"
                "MimeType=inode/directory;image/jpeg;image/png;image/webp;image/bmp;image/tiff;\n"
                "Categories=Graphics;Education;Utility;\n"
                "StartupNotify=true\n"
            ).encode("utf-8"),
            0o644,
        )
        add_file(
            f"usr/share/kio/servicemenus/{APP_NAME}.desktop",
            (
                "[Desktop Entry]\n"
                "Type=Service\n"
                "MimeType=inode/directory;image/*;\n"
                "Actions=resizeWithEOkulFoto\n\n"
                "[Desktop Action resizeWithEOkulFoto]\n"
                "Name=eOkul-Foto ile Boyutlandır\n"
                f"Icon={APP_NAME}\n"
                f"Exec=/usr/bin/{APP_NAME} %F\n"
            ).encode("utf-8"),
            0o644,
        )

    installed_kb = max(1, (total_bytes + 1023) // 1024)
    control_txt = (
        f"Package: {APP_NAME}\n"
        f"Version: {VERSION}\n"
        "Section: graphics\n"
        "Priority: optional\n"
        f"Architecture: {ARCH}\n"
        f"Installed-Size: {installed_kb}\n"
        "Maintainer: eOkul-Foto Geliştirici <destek@pardus.org.tr>\n"
        "Depends: python3 (>= 3.10), python3-pyqt6, python3-pil, python3-opencv, python3-numpy\n"
        "Description: Pardus e-Okul ve MEBBİS fotoğraf boyutlandırma aracı\n"
        " Öğrenci ve personel fotoğraflarını %100 çevrimdışı olarak e-Okul ve MEBBİS\n"
        " standartlarına göre kırpar, KB sınırına sıkıştırır ve toplu isimlendirir.\n"
    ).encode("utf-8")
    md5_txt = ("\n".join(md5_lines) + "\n").encode("utf-8")

    ctrl_buf = io.BytesIO()
    with tarfile.open(fileobj=ctrl_buf, mode="w:gz", format=tarfile.USTAR_FORMAT) as tf:
        _add_tar_bytes(tf, "./control", control_txt, 0o644, mtime)
        _add_tar_bytes(tf, "./md5sums", md5_txt, 0o644, mtime)

    ar_bytes = (
        b"!<arch>\n"
        + _ar_member("debian-binary", b"2.0\n", mtime)
        + _ar_member("control.tar.gz", ctrl_buf.getvalue(), mtime)
        + _ar_member("data.tar.gz", data_buf.getvalue(), mtime)
    )
    deb_path.write_bytes(ar_bytes)
    return deb_path


if __name__ == "__main__":
    out = build_deb(Path(__file__).resolve().parent.parent)
    print(f"DEB_BUILT: {out} ({out.stat().st_size} bytes)")
