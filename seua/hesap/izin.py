"""Kullanılmayan yıllık izin ücreti (İş K. m.59) ve izin hakkı (m.53)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from seua.cekirdek.para import D, tl, yuvarla
from seua.hesap.parametreler import ParametreDeposu
from seua.hesap.sonuc import HesapSonucu
from seua.hesap.vergi import damga_vergisi, gelir_vergisi, istisna_dus


def yillik_izin_hakki(kidem_yili: int, yas: int | None = None) -> int:
    """m.53: 1–5 yıl (5 dahil) 14, 5–15 yıl 20, 15 yıl ve fazla 26 gün; 18 yaş altı ve 50 yaş üstü en az 20."""
    if kidem_yili < 1:
        return 0
    gun = 14 if kidem_yili <= 5 else 20 if kidem_yili < 15 else 26
    if yas is not None and (yas <= 18 or yas >= 50):
        gun = max(gun, 20)
    return gun


@dataclass
class IzinGirdisi:
    cikis: date
    aylik_ciplak_brut: Decimal         # sözleşmenin sona erdiği tarihteki ücret (giydirilmemiş)
    kullanilmayan_gun: Decimal
    onceki_kumulatif_gv_matrahi: Decimal = Decimal(0)
    gv_istisnasi: Decimal = Decimal(0)
    dv_istisnasi: Decimal = Decimal(0)


def izin_hesapla(g: IzinGirdisi, param: ParametreDeposu) -> HesapSonucu:
    s = HesapSonucu("Kullanılmayan Yıllık İzin Ücreti")
    gunluk = yuvarla(D(g.aylik_ciplak_brut) / 30)
    brut = yuvarla(gunluk * D(g.kullanilmayan_gun))
    sgk_o = param.getir("sgk_isci_payi_orani", g.cikis)
    iss_o = param.getir("issizlik_isci_payi_orani", g.cikis)
    tarife_p = param.getir("gv_tarifesi_ucret", g.cikis)
    dv_p = param.getir("damga_vergisi_ucret_orani", g.cikis)
    s.kullanilan_parametreler += [p.etiket for p in (sgk_o, iss_o, tarife_p, dv_p)]

    sgk = yuvarla(brut * sgk_o.deger)
    iss = yuvarla(brut * iss_o.deger)
    matrah = brut - sgk - iss
    gv = istisna_dus(yuvarla(gelir_vergisi(matrah, g.onceki_kumulatif_gv_matrahi, tarife_p.deger)), g.gv_istisnasi)
    dv = istisna_dus(yuvarla(damga_vergisi(brut, dv_p.deger)), g.dv_istisnasi)
    s.aciklamalar += [
        f"Günlük ücret = {tl(g.aylik_ciplak_brut)} / 30 = {tl(gunluk)} TL; {g.kullanilmayan_gun} gün → brüt {tl(brut)} TL.",
        f"SGK işçi payı %{sgk_o.deger * 100:.0f}, işsizlik %{iss_o.deger * 100:.0f}; GV matrahı {tl(matrah)} TL.",
    ]
    s.uyarilar.append("SGK prime esas kazanç üst sınırı ve ayın diğer kazançları bu hesapta dikkate alınmadı; bordroyla kontrol edin.")
    s.ekle("izin_brut", "Brüt izin ücreti", brut)
    s.ekle("izin_sgk", "SGK işçi payı", sgk)
    s.ekle("izin_issizlik", "İşsizlik sigortası işçi payı", iss)
    s.ekle("izin_gv", "Gelir vergisi", gv)
    s.ekle("izin_damga", "Damga vergisi", dv)
    s.ekle("izin_net", "Net izin ücreti", brut - sgk - iss - gv - dv)
    return s
