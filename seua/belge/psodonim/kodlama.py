"""P0 sürüm 2 kodları ve eşlemeye göre metin kodlama.

GEÇİCİ: Kişi/varlık TESPİTİ, psodonim_pencere.pyw incelendikten sonra o programın mantığıyla
eklenecek (bkz. docs/kararlar.md K-10). Bu modül yalnızca onaylanmış eşlemeleri metne uygular.
"""
from __future__ import annotations

import re

from seua.belge.psodonim.metin import KESME, ad_varyantlari, kelime_deseni, tr_kucuk
from seua.cekirdek.kasa import Esleme

ROL_KODLARI = {
    "İ": "İşçi",
    "YTK": "İşveren yetkilisi",
    "AV": "Avukat",
    "ARB": "Arabulucu",
    "T": "Tanık",
    "BK": "Bilirkişi",
}

KOD_TURLERI = ["KİŞİ", "KİMLİK", "HESAP", "ADRES", "İLETİŞİM", "NO", "DOSYA", "DOĞUM_TARİHİ",
               "GÖRSEL", "KURUM", "ÖZEL", "DOLAYLI"]


class KodUretici:
    """Dosya içinde sıradaki kodu üretir: rol kodları İ-1, AV-2...; diğerleri [KİŞİ_001]..."""

    def __init__(self, mevcut: list[str] | None = None):
        self.mevcut = set(mevcut or [])

    def rol_kodu(self, rol: str) -> str:
        if rol not in ROL_KODLARI:
            raise ValueError(f"Geçersiz rol kodu: {rol}")
        n = 1
        while f"{rol}-{n}" in self.mevcut:
            n += 1
        kod = f"{rol}-{n}"
        self.mevcut.add(kod)
        return kod

    def tur_kodu(self, tur: str) -> str:
        if tur not in KOD_TURLERI:
            raise ValueError(f"Geçersiz kod türü: {tur}")
        n = 1
        while f"[{tur}_{n:03d}]" in self.mevcut:
            n += 1
        kod = f"[{tur}_{n:03d}]"
        self.mevcut.add(kod)
        return kod


def _uygula(metin: str, desen: re.Pattern, kod: str, ek_koru: bool) -> str:
    normal = tr_kucuk(metin)
    parcalar, son = [], 0
    for m in desen.finditer(normal):
        parcalar.append(metin[son:m.start()])
        ozgun = metin[m.start():m.end()]
        ek = ""
        if ek_koru:
            km = re.search(rf"[{KESME}]\w*$", ozgun)
            if km:
                ek = "'" + km.group()[1:]
        parcalar.append(kod + ek)
        son = m.end()
    parcalar.append(metin[son:])
    return "".join(parcalar)


def kodla(metin: str, eslemeler: list[Esleme]) -> str:
    """Onaylanmış eşlemeleri uygular. En uzun değerden başlar; ad eklerini kesmeyle korur."""
    adaylar: list[tuple[str, str, str]] = []  # (aranan, kod, tür)
    for e in eslemeler:
        for d in [e.deger, *e.varyantlar]:
            adaylar.append((d, e.kod, e.tur))
    adaylar.sort(key=lambda a: len(a[0]), reverse=True)
    for deger, kod, tur in adaylar:
        if tur in ("taraf", "KİŞİ"):
            v = ad_varyantlari(deger)
            for kisa in sorted(v["kisaltma"], key=len, reverse=True):   # "Y. Kaya", "Y.E.K."
                metin = _uygula(metin, re.compile(rf"(?<!\w){re.escape(kisa)}"), kod, False)
            for parca in sorted(v["kelime"], key=len, reverse=True):
                metin = _uygula(metin, kelime_deseni(parca), kod, True)
            # "İ-1 İ-1'nin" gibi art arda gelen aynı kodları birleştir.
            metin = re.sub(rf"{re.escape(kod)}(?:\s+{re.escape(kod)})+", kod, metin)
        else:
            if re.fullmatch(r"[\d\s.\-/]+|TR[\d\s]+", deger.strip(), re.IGNORECASE):
                hedef = re.sub(r"[\s.\-/]", "", deger)
                desen = r"[ .\-/]?".join(re.escape(c) for c in hedef)
                metin = re.sub(rf"(?<![\dA-Za-z]){desen}(?!\d)", kod, metin, flags=re.IGNORECASE)
            else:
                desen = re.compile(r"\s+".join(re.escape(p) for p in tr_kucuk(deger).split()))
                metin = _uygula(metin, desen, kod, False)
    return metin
