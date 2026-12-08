# Pardus e-Okul Fotoğraf Boyutlandırma Aracı (eOkul-Foto) — Teknik Şartname

## 1. Proje Amacı
Okullarda öğretmen ve idarecilerin öğrenci ve personel fotoğraflarını e-Okul ve MEBBİS standartlarına uygun hale getirmesi için geliştirilen, **%100 çevrimdışı (KVKK uyumlu)**, Türkçe arayüzlü, hafif Pardus (Debian) masaüstü fotoğraf boyutlandırma ve toplu isimlendirme uygulaması.

---

## 2. Kota Dostu Çalışma Kuralları (KESİN UYULACAK)
Bu proje, Antigravity kullanım hakkını (kota/bağlam) en verimli şekilde kullanmak üzere aşağıdaki kurallara göre yürütülür:

1. **Faz Bazlı İlerle:** Kullanıcı açıkça *"Faz X'i yap"* veya devam onayı vermedikçe bir sonraki faza geçme. Sadece aktif fazın dosyalarını yaz, doğrula ve dur.
2. **Çalışan Dosyaya Dokunma:** Önceki fazlarda test edilip onaylanmış dosyalarda gereksiz refactoring yapma; yalnızca yeni fazın entegrasyonu zorunlu kılıyorsa minimal ekleme yap.
3. **Kısa ve Modüler Kod:** Her Python dosyası tek bir sorumluluğa sahip olsun (tercihen **≤ 200 satır**).
4. **Bağlam/Kota Yönetimi:** Gereksiz proje taraması yapma; yalnızca bu `SPEC.md` dosyasını ve aktif fazda üzerinde çalışılan dosyaları oku.
5. **Bağımlılık Sınırı:** Sadece `PyQt6`, `Pillow`, `opencv-python-headless`, `numpy` kullan. Ek paket ekleme.
6. **Qt/OpenCV Çakışma Yasağı:** Kesinlikle `opencv-python` KURMA. Yalnızca `opencv-python-headless` kullan (`PyQt6` xcb eklenti çakışmasını önlemek için zorunludur).
7. **Sıfır İnternet Bağımlılığı:** Yüz algılama için yalnızca OpenCV'nin yerleşik Haar Cascade (`cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'`) dosyasını kullan. Harici model veya ağırlık dosyası indirme.

---

## 3. Fotoğraf Standartları ve Profiller

| Profil Adı | Boyut (Genişlik × Yükseklik) | Format | DPI | Maks. Dosya Boyutu | Kullanım Amacı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **e-Okul Öğrenci (Standart)** | `133 × 171 px` | JPEG (`.jpg`) | 300 | `20 KB` | Güncel e-Okul öğrenci vesikalık standardı |
| **MEBBİS Personel** | `133 × 171 px` | JPEG (`.jpg`) | 300 | `30 KB` | MEBBİS personel/öğretmen fotoğraf standardı |
| **e-Okul Klasik (Küçük)** | `105 × 120 px` | JPEG (`.jpg`) | 300 | `15 KB` | Eski/düşük boyut gerektiren sistemler |
| **Özel Profil** | Kullanıcı tanımlı | JPEG (`.jpg`) | 300 | Kullanıcı tanımlı | Okul içi özel ihtiyaçlar (JSON ile kalıcı saklama) |

---

## 4. Teknik Gereksinimler ve Kritik Kurallar

- **Güvenli Görüntü Okuma (EXIF & Türkçe Yol):** Doğrudan `cv2.imread` kullanma. Tüm görselleri `Pillow` üzerinden (`Image.open` → `ImageOps.exif_transpose` → `.convert("RGB")`) oku. Bu yöntem hem telefon fotoğraflarındaki yan/ters EXIF dönüklüğünü düzeltir hem de Türkçe karakterli klasör yollarında oluşabilecek hataları engeller.
- **Yüz Algılama ve Akıllı Kırpma:**
  - Haar Cascade ile tespit edilen yüzler arasından **en büyük yüzü** seç.
  - Baş üstü ve omuz payı bırakarak seçili profilin en-boy oranına göre kırp.
  - Yüz algılanamazsa üst-orta ağırlıklı güvenli merkez kırpma (fallback) uygula ve sonucu `face_detected=False` olarak işaretle (arayüzde uyarı gösterimi için).
- **Akıllı KB Sıkıştırma:**
  - JPEG kalitesini ikili arama (**binary search**, kalite aralığı `95 → 20`) ile hedef maksimum KB sınırının hemen altına indir.
  - Çıktıyı `optimize=True, dpi=(300, 300)` parametreleriyle kaydet.
- **Toplu İsimlendirme:**
  - Mevcut dosya adından öğrenci numarası ayıklama veya CSV/TXT sınıf listesi ile eşleştirme (`<ogrenci_no>.jpg`).
  - Çakışma durumunda mevcut dosyayı ezmeden güvenli uyarı ve otomatik son ek (`_1`, `_2`) üret.
- **Arayüz Akıcılığı:**
  - Toplu fotoğraf işleme mutlaka `QThread` içinde çalışır; ana arayüz donmaz ve `QProgressBar` anlık güncellenir.
- **Platform ve Paketleme:**
  - Tüm dosya yollarında `pathlib.Path` kullan.
  - `packaging/paketle.sh` betiği her zaman **LF** (`\n`) satır sonu ile kaydedilir.

---

## 5. Hedef Klasör Yapısı
```text
.
├── SPEC.md                  # Teknik şartname ve faz takip belgesi
├── requirements.txt         # Bağımlılık listesi (PyQt6, Pillow, opencv-python-headless, numpy)
├── main.py                  # Uygulama giriş noktası
├── core/
│   ├── __init__.py
│   ├── profiles.py          # e-Okul, MEBBİS ve özel profil ayarları (JSON)
│   ├── processor.py         # Yüz algılama, kırpma, ışık/kontrast, akıllı KB sıkıştırma
│   └── renamer.py           # Öğrenci no / CSV-TXT sınıf listesi ile toplu isimlendirme
├── ui/
│   ├── __init__.py
│   ├── main_window.py       # Ana pencere, sürükle-bırak alanı, profil seçimi, işlem çubuğu
│   ├── preview_grid.py      # İşlenen fotoğrafların kart bazlı önizleme ızgarası (boyut/KB bilgili)
│   └── crop_dialog.py       # Hatalı kırpılan tekil fotoğraflar için manuel kırpma penceresi
├── assets/
│   └── icon.png             # Uygulama ikonu
└── packaging/
    └── paketle.sh           # Pardus .deb paketi ve .desktop dosyası oluşturma betiği
```

---

## 6. Faz Planı (4 Faz)

### Faz 1 — Çekirdek Motor (`core/` ve `requirements.txt`)
- **Dosyalar:** `requirements.txt`, `core/__init__.py`, `core/profiles.py`, `core/processor.py`, `core/renamer.py`.
- **Kapsam:** Profil yönetimi (JSON okuma/yazma), Pillow tabanlı EXIF uyumlu görüntü okuma, Haar Cascade yüz algılama + fallback kırpma, ikili arama ile KB sıkıştırma, öğrenci no / CSV-TXT eşleştirme motoru.
- **Doğrulama:** Kısa bir Python doğrulama komutu ile profil yükleme, örnek görsel işleme ve isimlendirme testleri.

### Faz 2 — Ana Arayüz ve Önizleme (`main.py` ve `ui/`)
- **Dosyalar:** `main.py`, `ui/__init__.py`, `ui/main_window.py`, `ui/preview_grid.py`.
- **Kapsam:** Türkçe masaüstü arayüzü, klasör/dosya sürükle-bırak alanı, profil seçici, `QThread` tabanlı arka plan işleyici ve `QProgressBar`, işlenen fotoğrafların piksel/KB ve yüz algılama durumunu gösteren kart bazlı önizleme ızgarası.
- **Doğrulama:** Uygulamanın hatasız açılması ve toplu işleme akışının doğrulanması.

### Faz 3 — Manuel Kırpma ve Toplu İsimlendirme Entegrasyonu
- **Dosyalar:** `ui/crop_dialog.py` ve `ui/main_window.py` üzerinde minimal entegrasyon.
- **Kapsam:** Yüz algılanamayan veya hatalı kırpılan tekil fotoğraflar için etkileşimli manuel kırpma penceresi; CSV/TXT sınıf listesi yükleyerek toplu yeniden adlandırma ve hedef klasöre dışa aktarma.
- **Doğrulama:** Tekil yeniden kırpma ve sınıf listesiyle dışa aktarma akışının test edilmesi.

### Faz 4 — İkon ve Pardus Paketleme (`assets/` ve `packaging/`)
- **Dosyalar:** `assets/icon.png`, `packaging/paketle.sh`.
- **Kapsam:** Uygulama ikonunun oluşturulması ve Pardus (Debian) uyumlu `.deb` paketi ile `.desktop` başlatıcı dosyası üreten betiğin (LF satır sonuyla) hazırlanması.
- **Doğrulama:** Betik sözdizimi ve paket yapısı kontrolü.

---

## 7. Faz İlerleme Takibi

| Faz | Kapsam | Durum |
| :--- | :--- | :--- |
| **Faz 1** | Çekirdek Motor (`requirements.txt`, `core/*`) | ✅ Tamamlandı |
| **Faz 2** | Ana Arayüz ve Önizleme (`main.py`, `ui/main_window.py`, `ui/preview_grid.py`) | ✅ Tamamlandı |
| **Faz 3** | Manuel Kırpma ve Toplu İsimlendirme (`ui/crop_dialog.py`) | ✅ Tamamlandı |
| **Faz 4** | İkon ve Pardus Paketleme (`assets/icon.png`, `packaging/paketle.sh`) | ✅ Tamamlandı |

---

## 8. v2 Genel Amaçlı Geliştirmeler (Tamamlandı)
- **Çoklu Format ve Kırpma Modları:** JPEG, PNG ve WEBP çıkış formatları; `face` (yüz odaklı), `center` (merkezden kırp) ve `fit` (oranı koru/sığdır) modları ile 7 hazır profil (e-Okul, MEBBİS, Biyometrik, Web/Sunum HD, Kare 1080×1080, Belge WebP).
- **Özel Profil Yönetimi:** [ui/profile_dialog.py](file:///d:/ÖĞRETMEN%20KLASÖRLERİ/EFRAİL/Proje/parduseokulfotograf/ui/profile_dialog.py) üzerinden özel boyut, KB sınırı, format ve kırpma modu tanımlama/silme.
- **Toplu Düzenleme & İsimlendirme:** Döndürme (0°/90°/180°/270°), parlaklık, kontrast, siyah-beyaz, otomatik iyileştirme, işlem durdurma ve genel amaçlı *"Orijinal Adı Koru"* / *"Ön Ek + Sıra No"* isimlendirme modları.

---

## 9. v3 Gelişmiş Stüdyo ve Dışa Aktarma Özellikleri (Tamamlandı)
- **Kalıcı Ayarlar ([core/settings.py](file:///d:/ÖĞRETMEN%20KLASÖRLERİ/EFRAİL/Proje/parduseokulfotograf/core/settings.py)):** Tema, son profil, son isimlendirme modu ve son kayıt klasörünü hatırlama.
- **Gelişmiş Dışa Aktarma ([core/exporter.py](file:///d:/ÖĞRETMEN%20KLASÖRLERİ/EFRAİL/Proje/parduseokulfotograf/core/exporter.py)):** Alt klasör yapısını koruma, `.zip` arşivi oluşturma ve çok sayfalı A4 PDF albüm üretme.
- **Filigran ve Arka Plan Beyazlatma ([core/processor.py](file:///d:/ÖĞRETMEN%20KLASÖRLERİ/EFRAİL/Proje/parduseokulfotograf/core/processor.py)):** Yarı saydam metin/PNG logo filigranı ve OpenCV GrabCut tabanlı vesikalık arka plan beyazlatma.
- **Duyarlı Izgara ve Sağ Tık İşlemleri ([ui/preview_grid.py](file:///d:/ÖĞRETMEN%20KLASÖRLERİ/EFRAİL/Proje/parduseokulfotograf/ui/preview_grid.py), [ui/compare_dialog.py](file:///d:/ÖĞRETMEN%20KLASÖRLERİ/EFRAİL/Proje/parduseokulfotograf/ui/compare_dialog.py)):** Pencere genişliğine göre sütun ayarı, uyarılıları filtreleme, Önce/Sonra karşılaştırma, tekil döndürme ve listeden kaldırma.
- **Pardus Sağ Tık Menü Entegrasyonu ([packaging/paketle.sh](file:///d:/ÖĞRETMEN%20KLASÖRLERİ/EFRAİL/Proje/parduseokulfotograf/packaging/paketle.sh), [main.py](file:///d:/ÖĞRETMEN%20KLASÖRLERİ/EFRAİL/Proje/parduseokulfotograf/main.py)):** CLI dosya/klasör parametresi desteği ve KDE/Dolphin servis menüsü.
