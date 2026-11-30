"""Para ve sayı yardımcıları. Tüm hesaplar Decimal ile yapılır; float kullanılmaz."""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

KURUS = Decimal("0.01")


def D(deger) -> Decimal:
    """Herhangi bir değeri Decimal'e çevirir. Türkçe biçim ("207.655,63") desteklenir."""
    if isinstance(deger, Decimal):
        return deger
    if isinstance(deger, int):
        return Decimal(deger)
    if isinstance(deger, float):
        return Decimal(repr(deger))
    if isinstance(deger, str):
        return metinden_tutar(deger)
    raise TypeError(f"Sayıya çevrilemeyen tür: {type(deger).__name__}")


def yuvarla(deger: Decimal) -> Decimal:
    """Kuruşa, yarım yukarı yuvarlar (bkz. docs/kararlar.md K-03)."""
    return D(deger).quantize(KURUS, rounding=ROUND_HALF_UP)


_TUTAR_TEMIZ = re.compile(r"[^\d,.\-]")


def metinden_tutar(metin: str) -> Decimal:
    """'207.655,63 TL', '207655.63', '207,655.63' gibi biçimleri çözer."""
    s = _TUTAR_TEMIZ.sub("", metin.strip())
    if not s:
        raise ValueError(f"Tutar okunamadı: {metin!r}")
    if "," in s and "." in s:
        # Son görülen ayırıcı ondalık ayırıcıdır.
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if s.count(",") == 1 else s.replace(",", "")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    elif (
        s.count(".") == 1
        and len(s.split(".")[1]) == 3
        and s.split(".")[0].lstrip("-") not in ("", "0")
        and len(s.split(".")[0].lstrip("-")) <= 3
    ):
        # "264.060" → binlik ayırıcı kabul edilir (Türkçe yazım).
        s = s.replace(".", "")
    try:
        return Decimal(s)
    except InvalidOperation as exc:
        raise ValueError(f"Tutar okunamadı: {metin!r}") from exc


def tl(deger) -> str:
    """Decimal → '207.655,63' (Türkçe gösterim)."""
    d = yuvarla(D(deger))
    isaret = "-" if d < 0 else ""
    tam, ondalik = f"{abs(d):.2f}".split(".")
    gruplar = []
    while tam:
        gruplar.insert(0, tam[-3:])
        tam = tam[:-3]
    return f"{isaret}{'.'.join(gruplar)},{ondalik}"
