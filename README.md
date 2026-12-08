# eOkul-Foto — Pardus Fotoğraf Boyutlandırma ve Dönüştürme Stüdyosu

Okullarda öğretmen ve idarecilerin öğrenci/personel fotoğraflarını **e-Okul** ve **MEBBİS** standartlarına uygun hale getirmesi ve genel amaçlı toplu fotoğraf düzenleme/dönüştürme işlemleri için geliştirilen, **%100 çevrimdışı (KVKK uyumlu)**, Türkçe arayüzlü masaüstü uygulaması.

## Öne Çıkan Özellikler
- **7 Hazır Profil + Özel Profil Yöneticisi:** e-Okul Standart (`133×171 px`, 20 KB), MEBBİS Personel (`133×171 px`, 30 KB), e-Okul Klasik (`105×120 px`, 15 KB), Biyometrik Vesikalık (`591×709 px`), Web/Sunum HD (`1280×720`, oranı koru), Kare Paylaşım (`1080×1080`) ve Belge WebP (`1600×1600`).
- **Çoklu Format ve Kırpma Modları:** `JPEG`, `WEBP` ve `PNG` desteği; **Yüz Odaklı** (OpenCV Haar Cascade), **Merkez Kırp** ve **Oranı Koru (Sığdır)** modları.
- **Etkileşimli Manuel Kırpma ve Önce/Sonra Karşılaştırma:** Karta sol tıklayarak manuel kırpma, sağ tıklayarak yan yana karşılaştırma, tekil döndürme veya listeden kaldırma.
- **Toplu Düzenleme ve Filigran:** Döndürme (`0°/90°/180°/270°`), parlaklık, kontrast, siyah-beyaz, otomatik iyileştirme, vesikalık arka plan beyazlatma ve metin/PNG logo filigranı.
- **Toplu İsimlendirme ve Dışa Aktarma:** CSV/TXT sınıf listesi eşleştirme, genel amaçlı sıra no/orijinal ad koruma, alt klasör yapısını koruma, `.zip` arşivi ve **A4 PDF Albüm** çıktısı.
- **Modern Arayüz:** Açık / Koyu tema desteği, duyarlı önizleme ızgarası, kalıcı kullanıcı ayarları ve Pardus dosya yöneticisi sağ tık menüsü.

---

## Pardus / Debian Kurulumu (`.deb`)

[Releases](../../releases) sayfasından `eokul-foto_1.1.0_all.deb` paketini indirip kurabilirsiniz:

```bash
sudo apt update
sudo apt install ./eokul-foto_1.1.0_all.deb
```

Kurulum sonrası uygulama menüsünden **eOkul-Foto** olarak veya terminalden `eokul-foto` komutuyla başlatılabilir.

### Kaynak Koddan `.deb` Paketi Oluşturma
Pardus/Debian üzerinde:
```bash
chmod +x packaging/paketle.sh
./packaging/paketle.sh
```
Platformdan bağımsız Python paketleyici ile (`dist/eokul-foto_1.1.0_all.deb`):
```bash
python3 packaging/build_deb.py
```

---

## Windows / Kaynak Koddan Çalıştırma

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```
