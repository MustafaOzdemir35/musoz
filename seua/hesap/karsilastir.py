"""Yapay zekâ JSON'undaki rakamların hesap motoruyla karşılaştırılması (İlke 4)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from seua.cekirdek.para import D, tl

VARSAYILAN_TOLERANS = Decimal("0.05")
GUN_KALEMLERI = {"hizmet_gun", "ihbar_gun", "izin_gun"}


@dataclass
class Fark:
    kod: str
    yapay_zeka: Decimal | None
    motor: Decimal | None
    fark: Decimal | None
    durum: str  # uyumlu | farkli | motorda_yok | okunamadi

    @property
    def kirmizi(self) -> bool:
        return self.durum in ("farkli", "okunamadi")

    def __str__(self) -> str:
        if self.durum == "motorda_yok":
            return f"{self.kod}: yapay zekâ {tl(self.yapay_zeka)} – motorda karşılığı yok"
        if self.durum == "okunamadi":
            return f"{self.kod}: tutar okunamadı"
        return f"{self.kod}: yapay zekâ {tl(self.yapay_zeka)} / motor {tl(self.motor)} / fark {tl(self.fark)} [{self.durum}]"


def karsilastir(hesap_kalemleri: list[dict], motor: dict[str, Decimal],
                tolerans: Decimal = VARSAYILAN_TOLERANS) -> list[Fark]:
    farklar = []
    for kalem in hesap_kalemleri or []:
        kod = str(kalem.get("kod", "")).strip()
        try:
            ai = D(kalem.get("tutar"))
        except (TypeError, ValueError):
            farklar.append(Fark(kod, None, motor.get(kod), None, "okunamadi"))
            continue
        if kod not in motor:
            farklar.append(Fark(kod, ai, None, None, "motorda_yok"))
            continue
        m = D(motor[kod])
        fark = ai - m
        sinir = Decimal(0) if kod in GUN_KALEMLERI else tolerans
        farklar.append(Fark(kod, ai, m, fark, "uyumlu" if abs(fark) <= sinir else "farkli"))
    return farklar
