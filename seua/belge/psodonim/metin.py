"""Türkçe metin normalleştirme ve ad/numara varyantı üretimi."""
from __future__ import annotations

import re
import unicodedata

_TR_KUCUK = str.maketrans({"I": "ı", "İ": "i"})
_ASCII = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})
KESME = "'’`´ʼ"


def tr_kucuk(s: str) -> str:
    """Türkçe kurala uygun küçük harf (I→ı, İ→i)."""
    s = unicodedata.normalize("NFC", s)
    return s.translate(_TR_KUCUK).lower().replace("i̇", "i")


def ascii_kucuk(s: str) -> str:
    return tr_kucuk(s).translate(_ASCII)


def sadece_rakam(s: str) -> str:
    return re.sub(r"\D", "", s)


def rakam_birlestir(metin: str) -> str:
    """'123 456 789 50' → '12345678950' (rakamlar arasındaki boşluk, nokta, tire kaldırılır)."""
    return re.sub(r"(?<=\d)[ \t.\-/](?=\d)", "", metin)


def ad_parcalari(ad_soyad: str) -> list[str]:
    return [p for p in re.split(r"[\s\-]+", ad_soyad.strip()) if p]


def ad_varyantlari(ad_soyad: str) -> dict[str, set[str]]:
    """Bir kişi adı için aranacak biçimleri üretir.

    Dönen sözlük:
      'kelime'  – kelime başında aranır, ardından ek gelebilir ("Yunus Emre'nin", "Emre’ye")
      'ascii'   – ASCII'ye indirgenmiş metinde her yerde aranır (e-posta, kullanıcı adı: "yemre", "yunus.emre")
      'kisaltma'– baş harfli biçimler ("Y. Emre", "Y.E.")
    """
    parcalar = ad_parcalari(ad_soyad)
    kelime: set[str] = set()
    for uzunluk in range(len(parcalar), 0, -1):          # ardışık alt diziler: "yunus emre", "emre kaya"...
        for i in range(len(parcalar) - uzunluk + 1):
            parca = " ".join(parcalar[i:i + uzunluk])
            if uzunluk > 1 or len(parca) >= 3:
                kelime.add(tr_kucuk(parca))
    asc = [ascii_kucuk(p) for p in parcalar]
    ascii_v: set[str] = set()
    kisaltma: set[str] = set()
    if len(parcalar) >= 2:
        ad, soyad = asc[:-1], asc[-1]
        tam = "".join(asc)
        ascii_v |= {tam, ".".join(asc), "_".join(asc), "-".join(asc)}
        ascii_v |= {"".join(a[0] for a in ad) + soyad, asc[0] + soyad, soyad + asc[0], soyad + "".join(ad)}
        ascii_v |= {asc[0] + "." + soyad, asc[0][0] + "." + soyad, asc[0][0] + "_" + soyad}
        bas = "".join(tr_kucuk(p[0]) for p in parcalar)
        kisaltma |= {
            ".".join(bas) + ".",                                   # y.e.
            ". ".join(bas) + ".",                                  # y. e.
            ". ".join(tr_kucuk(p[0]) for p in parcalar[:-1]) + ". " + tr_kucuk(parcalar[-1]),  # y. emre
            tr_kucuk(parcalar[0]) + " " + tr_kucuk(parcalar[-1][0]) + ".",                     # yunus e.
            tr_kucuk(parcalar[0][0]) + ". " + tr_kucuk(parcalar[-1]),                           # y. kaya
            tr_kucuk(parcalar[0][0]) + "." + tr_kucuk(parcalar[-1]),                            # y.kaya
        }
    # ASCII biçimler çok kısa olursa yanlış pozitif üretir.
    ascii_v = {v for v in ascii_v if len(v.replace(".", "").replace("_", "").replace("-", "")) >= 5}
    return {"kelime": kelime, "ascii": ascii_v, "kisaltma": kisaltma}


def kelime_deseni(normal_ifade: str) -> re.Pattern:
    """Normalleştirilmiş metinde kelime başında arar; arkasından ek gelebilir.

    4 harf ve altı tek kelimelerde yalnızca tam kelime ya da kesme işaretli ek kabul edilir
    (ör. "Ali" → "Ali'nin" yakalanır, "alim" yakalanmaz).
    """
    govde = r"\s+".join(re.escape(p) for p in normal_ifade.split())
    if " " not in normal_ifade and len(normal_ifade) <= 4:
        kuyruk = rf"(?:[{KESME}]\w*)?(?!\w)"
    else:
        kuyruk = rf"(?:[{KESME}]?\w*)"
    return re.compile(rf"(?<!\w){govde}{kuyruk}", re.UNICODE)
