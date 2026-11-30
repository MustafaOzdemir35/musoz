"""Hesap sonuçları için ortak yapı."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from seua.cekirdek.para import tl

GUN_ANAHTARLARI = {"hizmet_gun", "ihbar_gun", "izin_gun"}


@dataclass
class HesapSonucu:
    baslik: str
    kalemler: dict[str, Decimal] = field(default_factory=dict)   # makine anahtarı → tutar
    etiketler: dict[str, str] = field(default_factory=dict)      # makine anahtarı → föy etiketi
    aciklamalar: list[str] = field(default_factory=list)         # föyde gösterilecek hesap adımları
    uyarilar: list[str] = field(default_factory=list)
    kullanilan_parametreler: list[str] = field(default_factory=list)
    bilgi: dict[str, object] = field(default_factory=dict)       # tutar dışı bilgiler (gün, yıl/ay/gün...)

    def ekle(self, anahtar: str, etiket: str, tutar: Decimal) -> None:
        self.kalemler[anahtar] = tutar
        self.etiketler[anahtar] = etiket

    def ozet(self) -> str:
        satirlar = [self.baslik]
        for k, v in self.kalemler.items():
            deger = f"{int(v)}" if k in GUN_ANAHTARLARI else f"{tl(v)} TL"
            satirlar.append(f"  {self.etiketler.get(k, k)}: {deger}")
        satirlar += [f"  ! {u}" for u in self.uyarilar]
        return "\n".join(satirlar)
