# KVKK Psödonimleştirme Aracı (sürüm 2.0)

Excel, CSV, TSV ve JSON listelerindeki kişisel verileri tespit eder ve takma kimliklerle değiştirir. Örneğin `Ahmet Yılmaz` → `KISI-6BBD12A0F3`. İşlemin tamamı bu bilgisayarda yapılır. Hiçbir veri internete gönderilmez.

## Kurulum (Windows)

1. [python.org](https://www.python.org/downloads/) adresinden Python 3'ü kurun. Kurulumda **"Add python.exe to PATH"** kutusunu işaretleyin.
2. ZIP'i indirdiyseniz önce ZIP'e sağ tıklayın: **Özellikler → "Engellemeyi kaldır" → Tamam**. Sonra **Tümünü ayıkla** deyin.
3. Klasördeki **`KVKK_Psodonim_Baslat.bat`** dosyasına çift tıklayın. İlk açılışta gerekli paketler (pandas, openpyxl) bir kez kurulur.

Listeyi `.bat` dosyasının üzerine sürükleyip bırakırsanız pencere o listeyle açılır.

## Kullanım

1. **Liste Seç** ile dosyayı açın. Program sütun başlıklarına ve içeriklere bakıp her sütun için bir işlem önerir.
2. Tabloyu kontrol edin. İşlemi değiştirmek için satıra **çift tıklayın**. Birden çok satırı birlikte değiştirmek için Ctrl/Shift ile seçip sağdan **Uygula**'ya basın.
   - **Sarı satırlar** dolaylı tanımlayıcıdır: il, ilçe, cinsiyet, departman, unvan, doğum yılı, maaş aralığı gibi. Tek başına kişiyi göstermezler, ama birleşince gösterebilirler.
   - **Kırmızı satırlar** KVKK m.6 kapsamındaki özel nitelikli verilerdir (sağlık, din, sabıka gibi). Varsayılan olarak silinirler.
   - Tablonun altındaki kutu, kaç kaydın 5'ten az kişiyle aynı özellikleri paylaştığını gösterir. Bir sütunu silince ya da işlemini değiştirince kutu hemen güncellenir.
3. Ayarları seçin:
   - **Gizli anahtar dosyası:** Aynı anahtarla işlenen listelerde aynı kişi aynı takma kimliği alır. Anahtar varsayılan olarak kullanıcı klasörünüzdeki `KVKK_Anahtarlar` klasöründe tutulur (ör. `C:\Users\<ad>\KVKK_Anahtarlar`). Yoksa ilk çalıştırmada oluşturulur.
   - **Geri dönüşü olmayan çıktı:** Tek seferlik bir anahtar kullanılır. Bu anahtar hiçbir yere kaydedilmez ve eşleştirme tablosu üretilmez. Takma kimliklerden kimse orijinal veriye dönemez.
   - **Bastır:** 5 kişilik eşiği (k) sağlamayan kayıtlarda en ayırt edici dolaylı tanımlayıcı `*` ile gizlenir. Kayıt hâlâ riskliyse sıradaki sütun gizlenir.
4. **Psödonimleştir**'e basın ve çıktının kaydedileceği yeri seçin.

## Çıktılar

| Dosya | Ne içerir | Kiminle paylaşılır |
|---|---|---|
| `<ad>_psodonim.xlsx` | Psödonim liste ve **"KVKK Bilgi"** sayfası (işlem tarihi, yöntem, her sütuna yapılan işlem, uyarılar). Bilgi sayfasında kişisel veri yoktur. | Yalnızca yetkili alıcılar |
| `<ad>_RAPOR_<zaman>.xlsx` | İşlem kaydı, risk özeti ve riskli özellik kombinasyonları | **Paylaşmayın** |
| `<ad>_ESLESTIRME_GIZLI_<zaman>.xlsx` | Takma kimlik → orijinal değer tablosu | **Kimseyle paylaşmayın**; kilitli yerde saklayın |

Çıktı, CSV verseniz bile her zaman `.xlsx` olur. Dosyada koyu ve sabit bir başlık satırı, filtreli tablo, içeriğe göre ayarlanmış sütun genişlikleri ve yatay sayfaya sığan yazdırma ayarı bulunur. `=` ile başlayan metinler formül olarak çalışmaz, düz metin olarak yazılır.

## Neye ne yapılır

| Sütun | Varsayılan işlem |
|---|---|
| Ad soyad, TCKN/kimlik no, telefon, e-posta, adres, IBAN, kart no, plaka, sicil/öğrenci/müşteri no | Takma kimlik |
| Doğum tarihi | 5 yıllık aralık (1987 → 1985-1989). Listede **yaş** sütunu da varsa doğum tarihi silinir. |
| Yaş | 5 yıllık aralık (39 → 35-39) |
| Maaş/gelir | Aralık (23.456 → 20.000-29.999) |
| Posta kodu | İlk 2 hane (34710 → 34***). Listede **il** sütunu da varsa posta kodu silinir. |
| Sağlık, din, sabıka gibi özel nitelikli veriler; imza, fotoğraf | Sütun silinir |
| Not, açıklama, yorum | Metin içinde e-posta, telefon, TCKN, IBAN, kart ve plaka takma kimliğe çevrilir. Listedeki ad-soyadlar notlarda da bulunup takma kimliğe çevrilir. "Ahmet Bey", "Sayın Kaya" gibi hitaplı isimler `[İSİM]` olur. |
| İl, cinsiyet, departman, unvan gibi dolaylı tanımlayıcılar | Dokunulmaz; k-anonimlik hesabına girer |

Başlığı tanınmayan sütunlarda program içeriğe bakar. Örneğin değerlerin çoğu geçerli TCKN ise sütunu TCKN olarak işaretler.

## Geri alma

**Geri Al…** düğmesine basın. Önce psödonim listeyi, sonra eşleştirme tablosunu seçin. Takma kimlikler orijinal değerlere döner.

Şu değerler geri gelmez: `*` ile bastırılanlar, aralığa indirilenler ve notlarda `[İSİM]` olanlar. Geri alınmış dosya gerçek kişisel veri içerir; işiniz bitince silin.

## Bilmeniz gerekenler

- **Psödonim veri hâlâ kişisel veridir.** Anahtar ya da eşleştirme tablosu varken kişiye geri ulaşılabilir. Anonim veri gibi serbestçe paylaşılamaz.
- **Küçük listelerde bastırma çok bilgi gizler.** 60 kişilik örnek listede 5 dolaylı tanımlayıcı bırakılınca doğum yılı ve maaş neredeyse tamamen `*` olur. Önce gerekmeyen dolaylı tanımlayıcıları silin (ör. unvan).
- **Notlardaki her isim yakalanmaz.** Listede geçmeyen ve hitapsız yazılmış isimler ("Görüşmeyi Kemal yaptı") ile sağlık bilgileri bulunamaz. Not sütunu hassassa silmek en güvenlisi.
- **"Her satırda farklı değerli sütunlar"** satırı raporda ayrıca listelenir. Program bu sütunları tanımamıştır ama kimlik numarası olabilirler; kontrol edin.
- Anahtarı kaybederseniz aynı kişilere aynı takma kimlikleri bir daha üretemezsiniz. Eşleştirme tablosu varsa geri alma yine çalışır.

## Komut satırı

```bat
python psodonimlestir.py liste.xlsx
python psodonimlestir.py liste.csv --bastir --k 5
python psodonimlestir.py liste.xlsx --sutun "Sicil=token" --sutun "Unvan=sil"
python psodonimlestir.py liste.xlsx --onizle
python psodonimlestir.py liste.xlsx --geri-donussuz
python psodonimlestir.py liste_psodonim.xlsx --geri-al liste_ESLESTIRME_GIZLI_20261124_082752.xlsx
```

İşlemler: `token`, `maske`, `yil`, `yil5`, `aralik`, `posta`, `metin`, `sil`, `koru`. Ayrıntı için `python psodonimlestir.py --help` yazın.

## Dosyalar

| Dosya | Görevi |
|---|---|
| `psodonimlestir.py` | Tespit, maskeleme, risk analizi, Excel yazımı ve komut satırı (asıl iş burada yapılır) |
| `psodonim_pencere.pyw` | Pencere arayüzü |
| `KVKK_Psodonim_Baslat.bat` | Windows başlatıcısı |
| `ornek_liste.xlsx` | **Sahte** kişilerden oluşan 60 satırlık deneme listesi (`ornek_olustur.py` üretir) |
| `test_psodonim.py` | Testler: `python -m pytest test_psodonim.py` |

Takma kimlikler gizli anahtarlı HMAC-SHA256 ile üretilir. Kimliğin ilk 10 onaltılık hanesi kullanılır.
