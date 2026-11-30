"""Anlaşma tutarının taksitlere kalem bazında bölüştürülmesi. Kuruş farkı son taksite (K-04)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from seua.cekirdek.para import KURUS, D, tl


@dataclass
class TaksitSatiri:
    sira: int
    vade: date | None
    tutar: Decimal
    paylar: dict[str, Decimal] = field(default_factory=dict)


def _esit_bol(toplam: Decimal, n: int) -> list[Decimal]:
    pay = (toplam / n).quantize(KURUS, rounding=ROUND_HALF_UP)
    return [pay] * (n - 1) + [toplam - pay * (n - 1)]


def taksitlere_bol(
    kalemler: list[tuple[str, Decimal]],
    taksit_sayisi: int | None = None,
    *,
    taksit_tutarlari: list[Decimal] | None = None,
    vadeler: list[date] | None = None,
    toplam: Decimal | None = None,
) -> list[TaksitSatiri]:
    """Kalemleri (ör. net kıdem, ek ödeme) taksitlere bölüştürür.

    - Taksit tutarları verilmezse toplam eşit bölünür, kuruş farkı son taksite eklenir.
    - Her kalem (sonuncusu hariç) her taksitte kendi payına göre bölünür; kuruş farkı son taksite.
    - Son kalem, taksit tutarından diğer kalemler düşülerek bulunur; böylece hem kalem toplamları
      hem taksit toplamları kuruşu kuruşuna tutar.
    """
    kalemler = [(ad, D(t)) for ad, t in kalemler]
    kalem_toplami = sum((t for _, t in kalemler), Decimal(0))
    if toplam is not None and D(toplam) != kalem_toplami:
        raise ValueError(f"Kalemler toplamı ({tl(kalem_toplami)}) anlaşma tutarına ({tl(toplam)}) eşit değil.")
    if taksit_tutarlari is None:
        if not taksit_sayisi or taksit_sayisi < 1:
            raise ValueError("Taksit sayısı en az 1 olmalı.")
        taksit_tutarlari = _esit_bol(kalem_toplami, taksit_sayisi)
    else:
        taksit_tutarlari = [D(t) for t in taksit_tutarlari]
        if sum(taksit_tutarlari, Decimal(0)) != kalem_toplami:
            raise ValueError("Taksit tutarları toplamı kalemler toplamına eşit değil.")
    n = len(taksit_tutarlari)
    if vadeler is not None and len(vadeler) != n:
        raise ValueError("Vade sayısı taksit sayısına eşit olmalı.")

    oranlar = [t / kalem_toplami for t in taksit_tutarlari]
    satirlar = [TaksitSatiri(i + 1, vadeler[i] if vadeler else None, taksit_tutarlari[i]) for i in range(n)]
    for ad, tutar in kalemler[:-1]:
        paylar = [(tutar * o).quantize(KURUS, rounding=ROUND_HALF_UP) for o in oranlar[:-1]]
        paylar.append(tutar - sum(paylar, Decimal(0)))
        for satir, pay in zip(satirlar, paylar):
            satir.paylar[ad] = pay
    son_ad = kalemler[-1][0]
    for satir in satirlar:
        satir.paylar[son_ad] = satir.tutar - sum(satir.paylar.values(), Decimal(0))
    son_kalem_toplami = sum((s.paylar[son_ad] for s in satirlar), Decimal(0))
    assert son_kalem_toplami == kalemler[-1][1], "Bölüştürme tutarsız"
    negatif = [s.sira for s in satirlar if any(p < 0 for p in s.paylar.values())]
    if negatif:
        raise ValueError(f"Bölüştürmede negatif pay oluştu (taksit {negatif}); taksit tutarlarını kontrol edin.")
    return satirlar
