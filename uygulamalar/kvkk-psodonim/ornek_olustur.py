#!/usr/bin/env python3
"""Tamamen SAHTE kişilerden oluşan 60 satırlık örnek liste üretir (ornek_liste.xlsx).
Adlar, TCKN'ler, telefonlar ve e-postalar rastgele üretilmiştir; gerçek kişilere ait değildir."""
import random
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from psodonimlestir import excel_yaz  # noqa: E402

ADLAR = ["Ahmet", "Ayşe", "Mehmet", "Fatma", "Ali", "Zeynep", "Mustafa", "Elif", "Hüseyin", "Emine",
         "İbrahim", "Hatice", "Murat", "Selin", "Burak", "Esra", "Kemal", "Derya", "Okan", "İrem"]
SOYADLAR = ["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Yıldız", "Aydın", "Öztürk", "Arslan",
            "Doğan", "Kılıç", "Aslan", "Çetin", "Kara", "Koç", "Kurt", "Özkan", "Şimşek"]
DEPARTMAN = ["Satış", "Finans", "Hukuk", "İnsan Kaynakları", "Bilgi İşlem"]
UNVAN = ["Uzman", "Müdür", "Asistan", "Şef"]
IL = [("İstanbul", "34"), ("Ankara", "06"), ("İzmir", "35"), ("Adana", "01")]
SAGLIK = ["", "", "", "Diyabet", "Astım", "", "Hipertansiyon"]


def sahte_tckn(r):
    d = [r.randint(1, 9)] + [r.randint(0, 9) for _ in range(8)]
    d.append(((sum(d[0:9:2]) * 7) - sum(d[1:8:2])) % 10)
    d.append(sum(d) % 10)
    return "".join(map(str, d))


def ascii_ad(s):
    return s.lower().translate(str.maketrans("çğıöşüİ", "cgiosui")).replace("̇", "")


def olustur(yol: Path, n: int = 60, tohum: int = 7) -> Path:
    r = random.Random(tohum)
    satirlar = []
    for i in range(1, n + 1):
        ad, soyad = r.choice(ADLAR), r.choice(SOYADLAR)
        il, plaka = r.choice(IL)
        tel = f"05{r.randint(30, 59)} {r.randint(100, 999)} {r.randint(10, 99)} {r.randint(10, 99)}"
        notlar = r.choice([
            "", "",
            f"{ad} Bey izin talep etti, tel: 05{r.randint(30, 59)}{r.randint(1000000, 9999999)}",
            f"Yöneticisi {r.choice(ADLAR)} Hanım onayladı.",
            f"Sayın {soyad} ile görüşüldü.",
            f"{ad} {soyad} toplantıya katılmadı.",
            f"Bordro bilgisi {ascii_ad(ad)}.{ascii_ad(soyad)}@ornek.com.tr adresine gönderildi.",
            "=HYPERLINK(\"http://ornek.invalid\",\"tıkla\")",
        ])
        satirlar.append({
            "Sıra": i,
            "Ad Soyad": f"{ad} {soyad}",
            "TC Kimlik No": sahte_tckn(r),
            "Cinsiyet": r.choice(["K", "E"]),
            "Doğum Tarihi": date(r.randint(1965, 2003), r.randint(1, 12), r.randint(1, 28)),
            "Departman": r.choice(DEPARTMAN),
            "Unvan": r.choice(UNVAN),
            "İl": il,
            "Posta Kodu": f"{plaka}{r.randint(100, 999)}",
            "Telefon": tel,
            "E-posta": f"{ascii_ad(ad)}.{ascii_ad(soyad)}{i}@ornek.com.tr",
            "Maaş": r.randint(25, 95) * 1000 + r.randint(0, 999),
            "Sağlık Raporu": r.choice(SAGLIK),
            "Notlar": notlar,
        })
    df = pd.DataFrame(satirlar)
    df["Doğum Tarihi"] = pd.to_datetime(df["Doğum Tarihi"])
    # Formül gibi görünen notun düz metin kalması için aracın kendi Excel yazıcısı kullanılır.
    return excel_yaz(yol, {"Personel": df})


if __name__ == "__main__":
    hedef = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("ornek_liste.xlsx")
    print(olustur(hedef))
