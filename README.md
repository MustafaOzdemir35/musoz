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

## Belge Asistanı (`belge_asistani/`, ayrı araç)

SEUA'dan bağımsız, **internete bağlanan** bir soru-cevap asistanıdır (Claude Agent SDK). SEUA'nın API'siz
kuralını bozmamak için ayrı paket olarak durur; `seua/` hiçbir yerden onu içe aktarmaz.

- `belge_asistani/belgeler/` klasöründeki PDF ve Word (.docx) dosyalarını okur, madde madde böler
  (`MADDE 5 –`, `Geçici Madde 1`, `5. Madde`; MADDE yoksa `1.`, `2.3` gibi numaralı başlıklar).
- Ajanın yerleşik araçları kapalıdır; yalnızca `belgeleri_listele`, `belgede_ara`, `madde_getir` araçlarını kullanır.
- Her cevabın sonunda `Dayanak: - <belge>, Madde <no> (s. <sayfa>)` listesi verir.
- Belgede cevap yoksa: **"Bu konuda belge bulunmuyor, RSUGB'ye başvurun."** Hiçbir belgeye atıf yapmayan
  cevaplar da kod tarafında bu cümleyle değiştirilir.

```
pip install -r belge_asistani/requirements.txt
claude login            # ya da ANTHROPIC_API_KEY ortam değişkeni
python -m belge_asistani                       # etkileşimli (/yenile, /cikis)
python -m belge_asistani "Evlilik izni kaç gün?"
python -m belge_asistani --klasor D:\Yonergeler
```

Windows'ta `belge_asistani.bat`. Model `BELGE_ASISTANI_MODEL` ortam değişkeni ya da `--model` ile değiştirilebilir.
Belgeler klasörünün içeriği git'e eklenmez.
