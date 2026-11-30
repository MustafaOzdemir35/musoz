# SEUA – Sona Erme Uyum Asistanı (sürüm 2, API'siz)

İş sözleşmesinin sona ermesi sürecini dosya bazında yöneten, Windows'ta yerel çalışan masaüstü uygulaması.
Yapay zekâya hiçbir şekilde doğrudan bağlanmaz: paketler panoya kopyalanır, kullanıcı elle yapıştırır.

## Durum (MVP – 1. adım: çekirdek katman)

| Bileşen | Durum |
|---|---|
| Hesap motoru: kıdem, ihbar, izin, GV (kümülatif), damga, taksit bölüştürme | ✅ testli |
| Parametre tablosu (geçerlilik tarihi + kaynak, dönem uyarısı) | ✅ testli |
| Süre motoru + resmî tatil takvimi | ✅ testli |
| Şifreli kasa (eşleme tablosu, özgün belgeler) | ✅ testli |
| Ağ kilidi + statik ağ kütüphanesi taraması | ✅ testli |
| Yerel kalıntı denetimi + kodlama | ✅ testli (tespit: `psodonim_pencere.pyw` bekleniyor) |
| Pano köprüsü (AIBridge), paket a–f, bölme, yanıt/JSON ayrıştırma, karşılaştırma, öneriler, denetim izi | ✅ testli |
| PySide6 arayüzü, belge okuma/OCR, Ek-1…Ek-5 şablonları, föy .docx | ⏳ sıradaki adım |

## Geliştirme

```
pip install -r requirements.txt
python -m pytest
```

Kararlar: `docs/kararlar.md` · Kabul testleri: `tests/kabul/`
