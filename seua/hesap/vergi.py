"""Gelir vergisi (kümülatif matrah) ve damga vergisi."""
from __future__ import annotations

from decimal import Decimal

from seua.cekirdek.para import D, yuvarla

Tarife = list[tuple[Decimal | None, Decimal]]


def tarife_vergisi(matrah: Decimal, tarife: Tarife) -> Decimal:
    """GVK m.103 artan oranlı tarife; yuvarlanmamış değer döner."""
    matrah = D(matrah)
    if matrah <= 0:
        return Decimal(0)
    vergi = Decimal(0)
    alt = Decimal(0)
    for ust, oran in tarife:
        if ust is None or matrah <= ust:
            return vergi + (matrah - alt) * oran
        vergi += (ust - alt) * oran
        alt = ust
    return vergi


def gelir_vergisi(matrah: Decimal, onceki_kumulatif: Decimal, tarife: Tarife) -> Decimal:
    """Kümülatif matrah yöntemiyle bu ödemeye isabet eden gelir vergisi (yuvarlanmamış)."""
    onceki = D(onceki_kumulatif)
    return tarife_vergisi(onceki + D(matrah), tarife) - tarife_vergisi(onceki, tarife)


def damga_vergisi(brut: Decimal, oran: Decimal) -> Decimal:
    return D(brut) * D(oran)


def istisna_dus(vergi: Decimal, istisna: Decimal) -> Decimal:
    """Asgari ücret istisnası gibi tutarları vergiden düşer; sonuç sıfırın altına inmez."""
    return max(Decimal(0), D(vergi) - D(istisna))


__all__ = ["tarife_vergisi", "gelir_vergisi", "damga_vergisi", "istisna_dus", "yuvarla"]
