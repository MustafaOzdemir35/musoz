"""Tarih yardımcıları: gün sayımı, yıl/ay/gün ayrıştırma, ay ekleme."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import Enum


class GunSayimi(str, Enum):
    """Hizmet süresi sayım yöntemi (bkz. docs/kararlar.md K-01)."""

    FARK = "fark"  # çıkış − giriş (kabul testi: 14.10.2023 → 07.08.2026 = 1.028 gün)
    BASLANGIC_DAHIL = "baslangic_dahil"  # giriş ve çıkış günü dahil (+1)


# Kullanıcı kararı (K-01): varsayılan sayım başlangıç dahil.
VARSAYILAN_GUN_SAYIMI = GunSayimi.BASLANGIC_DAHIL


@dataclass(frozen=True)
class YilAyGun:
    yil: int
    ay: int
    gun: int

    @property
    def toplam_ay(self) -> int:
        return self.yil * 12 + self.ay

    def __str__(self) -> str:
        return f"{self.yil} yıl {self.ay} ay {self.gun} gün"


def tarih_oku(deger) -> date:
    if isinstance(deger, datetime):
        return deger.date()
    if isinstance(deger, date):
        return deger
    s = str(deger).strip()
    for bicim in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, bicim).date()
        except ValueError:
            continue
    raise ValueError(f"Tarih okunamadı: {deger!r}")


def tr_tarih(t: date) -> str:
    return t.strftime("%d.%m.%Y")


def _bitis(baslangic: date, bitis: date, yontem: GunSayimi) -> date:
    if bitis < baslangic:
        raise ValueError("Çıkış tarihi giriş tarihinden önce olamaz.")
    return bitis + timedelta(days=1) if yontem == GunSayimi.BASLANGIC_DAHIL else bitis


def gun_sayisi(baslangic: date, bitis: date, yontem: GunSayimi = VARSAYILAN_GUN_SAYIMI) -> int:
    return (_bitis(baslangic, bitis, yontem) - baslangic).days


def yil_ay_gun(baslangic: date, bitis: date, yontem: GunSayimi = VARSAYILAN_GUN_SAYIMI) -> YilAyGun:
    son = _bitis(baslangic, bitis, yontem)
    yil = son.year - baslangic.year
    ay = son.month - baslangic.month
    gun = son.day - baslangic.day
    if gun < 0:
        ay -= 1
        onceki_ay = son.month - 1 or 12
        onceki_yil = son.year if son.month > 1 else son.year - 1
        gun += calendar.monthrange(onceki_yil, onceki_ay)[1]
    if ay < 0:
        yil -= 1
        ay += 12
    return YilAyGun(yil, ay, gun)


def ay_ekle(t: date, ay: int) -> date:
    """Aynı gün numarasına ay ekler; ay sonunu aşarsa ayın son günü (TBK m.92 kıyası)."""
    toplam = t.month - 1 + ay
    yil = t.year + toplam // 12
    a = toplam % 12 + 1
    g = min(t.day, calendar.monthrange(yil, a)[1])
    return date(yil, a, g)


def yil_ekle(t: date, yil: int) -> date:
    return ay_ekle(t, 12 * yil)
