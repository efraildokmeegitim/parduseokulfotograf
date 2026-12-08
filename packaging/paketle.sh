#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

APP_NAME="eokul-foto"
VERSION="1.1.0"
ARCH="all"
BUILD_DIR="${PROJECT_ROOT}/build/deb/${APP_NAME}_${VERSION}_${ARCH}"
DIST_DIR="${PROJECT_ROOT}/dist"

if ! command -v dpkg-deb >/dev/null 2>&1; then
    echo "Hata: dpkg-deb bulunamadı. Bu betik Pardus/Debian üzerinde çalıştırılmalıdır." >&2
    exit 1
fi

rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}/DEBIAN"
mkdir -p "${BUILD_DIR}/opt/${APP_NAME}"
mkdir -p "${BUILD_DIR}/usr/bin"
mkdir -p "${BUILD_DIR}/usr/share/applications"
mkdir -p "${BUILD_DIR}/usr/share/kio/servicemenus"
mkdir -p "${BUILD_DIR}/usr/share/icons/hicolor/256x256/apps"
mkdir -p "${DIST_DIR}"

cp "${PROJECT_ROOT}/main.py" "${PROJECT_ROOT}/requirements.txt" "${BUILD_DIR}/opt/${APP_NAME}/"
cp -r "${PROJECT_ROOT}/core" "${PROJECT_ROOT}/ui" "${PROJECT_ROOT}/assets" "${BUILD_DIR}/opt/${APP_NAME}/"
find "${BUILD_DIR}/opt/${APP_NAME}" -type d -name "__pycache__" -exec rm -rf {} +
find "${BUILD_DIR}/opt/${APP_NAME}" -type f -name "*.pyc" -delete

cp "${PROJECT_ROOT}/assets/icon.png" "${BUILD_DIR}/usr/share/icons/hicolor/256x256/apps/${APP_NAME}.png"

cat << 'EOF' > "${BUILD_DIR}/usr/bin/${APP_NAME}"
#!/usr/bin/env bash
exec python3 /opt/eokul-foto/main.py "$@"
EOF
chmod 755 "${BUILD_DIR}/usr/bin/${APP_NAME}"

cat << 'EOF' > "${BUILD_DIR}/usr/share/applications/${APP_NAME}.desktop"
[Desktop Entry]
Type=Application
Name=eOkul-Foto
GenericName=Fotoğraf Boyutlandırma Aracı
Comment=e-Okul ve MEBBİS uyumlu çevrimdışı fotoğraf boyutlandırma ve isimlendirme aracı
Exec=/usr/bin/eokul-foto %F
Icon=eokul-foto
Terminal=false
MimeType=inode/directory;image/jpeg;image/png;image/webp;image/bmp;image/tiff;
Categories=Graphics;Education;Utility;
StartupNotify=true
EOF
chmod 644 "${BUILD_DIR}/usr/share/applications/${APP_NAME}.desktop"

cat << 'EOF' > "${BUILD_DIR}/usr/share/kio/servicemenus/${APP_NAME}.desktop"
[Desktop Entry]
Type=Service
MimeType=inode/directory;image/*;
Actions=resizeWithEOkulFoto

[Desktop Action resizeWithEOkulFoto]
Name=eOkul-Foto ile Boyutlandır
Icon=eokul-foto
Exec=/usr/bin/eokul-foto %F
EOF
chmod 644 "${BUILD_DIR}/usr/share/kio/servicemenus/${APP_NAME}.desktop"

cat << EOF > "${BUILD_DIR}/DEBIAN/control"
Package: ${APP_NAME}
Version: ${VERSION}
Section: graphics
Priority: optional
Architecture: ${ARCH}
Maintainer: eOkul-Foto Geliştirici <destek@pardus.org.tr>
Depends: python3 (>= 3.10), python3-pyqt6, python3-pil, python3-opencv, python3-numpy
Description: Pardus e-Okul ve MEBBİS fotoğraf boyutlandırma aracı
 Öğrenci ve personel fotoğraflarını %100 çevrimdışı olarak e-Okul ve MEBBİS
 standartlarına göre kırpar, KB sınırına sıkıştırır ve toplu isimlendirir.
EOF
chmod 644 "${BUILD_DIR}/DEBIAN/control"

DEB_OUT="${DIST_DIR}/${APP_NAME}_${VERSION}_${ARCH}.deb"
dpkg-deb --build --root-owner-group "${BUILD_DIR}" "${DEB_OUT}"
echo "Paket oluşturuldu: ${DEB_OUT}"
