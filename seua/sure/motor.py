"""Süre motoru: sona erme şekline ve olay tarihlerine göre süreleri üretir."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from seua.cekirdek.tarih import ay_ekle, tr_tarih, yil_ekle
from seua.sure.takvim import TatilTakvimi

KURAL_DOSYASI = Path(__file__).resolve().parents[1] / "veri" / "sure_kurallari.json"

SONA_ERME_SEKILLERI = {
    "ikale": "İkale (bozma sözleşmesi)",
    "isveren_bildirimli": "İşverence bildirimli fesih (İş K. m.17–18)",
    "isveren_hakli": "İşverence haklı fesih (İş K. m.25)",
    "isci_hakli": "İşçi tarafından haklı fesih (İş K. m.24)",
    "isci_istifa": "İşçinin bildirimli feshi (istifa)",
    "emeklilik": "Emeklilik / yaşlılık aylığı",
    "belirli_sure_bitimi": "Belirli süreli sözleşmenin bitimi",
}


@dataclass
class Sure:
    kural: str
    ad: str
    baslangic: date
    son_gun: date
    dayanak: str
    en_erken: bool = False
    not_: str = ""

    def __str__(self) -> str:
        etiket = "En erken" if self.en_erken else "Son gün"
        return f"{self.ad}: {etiket} {tr_tarih(self.son_gun)} ({self.dayanak}){' – ' + self.not_ if self.not_ else ''}"


class SureMotoru:
    def __init__(self, takvim: TatilTakvimi, kural_dosyasi: Path = KURAL_DOSYASI):
        self.takvim = takvim
        veri = json.loads(Path(kural_dosyasi).read_text(encoding="utf-8"))
        self.kurallar = veri["kurallar"]
        self.odeme_kurallari = veri["odeme_kurallari"]

    def _ileri(self, bas: date, tur: str, miktar: int) -> date:
        if tur == "gun":
            return bas + timedelta(days=miktar)
        if tur == "ay":
            return ay_ekle(bas, miktar)
        if tur == "yil":
            return yil_ekle(bas, miktar)
        if tur == "is_gunu":
            return self.takvim.is_gunu_ekle(bas, miktar)
        if tur == "izleyen_ay_gunu":
            sonraki = ay_ekle(bas.replace(day=1), 1)
            return sonraki.replace(day=miktar)
        raise ValueError(f"Bilinmeyen süre türü: {tur}")

    def _uygula(self, kural: dict, bas: date, miktar: int, ad: str | None = None) -> Sure:
        ham = self._ileri(bas, kural["tur"], miktar)
        son = self.takvim.ilk_is_gunu(ham) if kural.get("kaydir") else ham
        not_ = ""
        if son != ham:
            not_ = f"{tr_tarih(ham)} tatile denk geldiği için ilk iş gününe kaydırıldı"
        return Sure(kural["kod"], ad or kural["ad"], bas, son, kural["dayanak"], bool(kural.get("en_erken")), not_)

    def olustur(self, sona_erme_sekli: str, olaylar: dict[str, date], *, ayarlar: dict | None = None,
                odeme_tarihleri: list[tuple[str, date]] | None = None) -> tuple[list[Sure], list[str]]:
        """Süreleri ve uyarıları döner. olaylar: {'sona_erme': date, 'fesih_tebligi': date, ...}."""
        ayarlar = ayarlar or {}
        sureler: list[Sure] = []
        uyarilar: list[str] = []
        for k in self.kurallar:
            if k["sekiller"] != "*" and sona_erme_sekli not in k["sekiller"]:
                continue
            bas = olaylar.get(k["olay"])
            if bas is None:
                if k["olay"] in ("sona_erme", "fesih_tebligi", "ogrenme"):
                    uyarilar.append(f"'{k['ad']}' için '{k['olay']}' tarihi girilmedi.")
                continue
            miktar = k.get("miktar")
            if miktar is None:
                miktar = ayarlar.get(k["miktar_ayar"], k.get("varsayilan"))
                if miktar is None:
                    uyarilar.append(f"'{k['ad']}' için süre (gün) dosya ayarlarında tanımlı değil.")
                    continue
            sureler.append(self._uygula(k, bas, int(miktar)))
        for etiket, t in odeme_tarihleri or []:
            for k in self.odeme_kurallari:
                sureler.append(self._uygula(k, t, k["miktar"], f"{k['ad']} ({etiket})"))
        yillar = {s.son_gun.year for s in sureler if not s.en_erken and s.son_gun.year < 2100}
        for yil in sorted(yillar):
            if yil <= date.today().year + 1 and (u := self.takvim.eksik_yil_uyarisi(yil)):
                uyarilar.append(u)
        sureler.sort(key=lambda s: s.son_gun)
        return sureler, uyarilar
