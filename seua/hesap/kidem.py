"""Kıdem tazminatı (1475 s. K. m.14). Kurallar: docs/kararlar.md K-01..K-04."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from seua.cekirdek.para import D, tl, yuvarla
from seua.cekirdek.tarih import VARSAYILAN_GUN_SAYIMI, GunSayimi, gun_sayisi, tr_tarih, yil_ay_gun
from seua.hesap.parametreler import ParametreDeposu
from seua.hesap.sonuc import HesapSonucu
from seua.hesap.vergi import damga_vergisi


@dataclass
class KidemGirdisi:
    giris: date
    cikis: date
    aylik_giydirilmis_brut: Decimal     # giydirilmiş aylık brüt ücret (K-02)
    gun_sayimi: GunSayimi = VARSAYILAN_GUN_SAYIMI
    dusulecek_gun: int = 0              # ör. ücretsiz izin, hizmete sayılmayan süreler
    olay_tarihi: date | None = None     # tavan için esas tarih; boşsa çıkış tarihi


def kidem_hesapla(g: KidemGirdisi, param: ParametreDeposu) -> HesapSonucu:
    s = HesapSonucu("Kıdem Tazminatı")
    olay = g.olay_tarihi or g.cikis
    ucret = D(g.aylik_giydirilmis_brut)

    takvim_gunu = gun_sayisi(g.giris, g.cikis, g.gun_sayimi)
    gun = takvim_gunu - int(g.dusulecek_gun)
    yag = yil_ay_gun(g.giris, g.cikis, g.gun_sayimi)
    s.bilgi.update(takvim_gunu=takvim_gunu, hizmet_gunu=gun, yil_ay_gun=str(yag), gun_sayimi=g.gun_sayimi.value)
    s.aciklamalar.append(
        f"Hizmet: {tr_tarih(g.giris)} – {tr_tarih(g.cikis)} = {takvim_gunu} takvim günü ({yag}); "
        f"sayım: {'başlangıç dahil' if g.gun_sayimi == GunSayimi.BASLANGIC_DAHIL else 'tarih farkı'}."
    )
    if g.dusulecek_gun:
        s.aciklamalar.append(f"Hizmetten düşülen: {g.dusulecek_gun} gün → hesaba esas {gun} gün.")

    if gun < 365:
        s.uyarilar.append("Hizmet süresi 1 yıldan az: kıdem tazminatı hakkı doğmaz (1475 s.K. m.14).")

    tavan_p = param.getir("kidem_tavani", olay)
    tavan = tavan_p.deger
    s.kullanilan_parametreler.append(f"Kıdem tavanı {tl(tavan)} TL – {tavan_p.etiket}")
    if not tavan_p.dogrulandi:
        s.uyarilar.append("Kıdem tavanı parametresi doğrulanmamış; resmî kaynakla kontrol edin.")
    esas = min(ucret, tavan)
    if ucret > tavan:
        s.uyarilar.append(f"Giydirilmiş ücret ({tl(ucret)} TL) tavanı aşıyor; tavan ({tl(tavan)} TL) esas alındı.")
    s.aciklamalar.append(f"Esas aylık ücret: min({tl(ucret)}; tavan {tl(tavan)}) = {tl(esas)} TL.")

    dv_p = param.getir("damga_vergisi_ucret_orani", olay)
    s.kullanilan_parametreler.append(f"Damga vergisi oranı {dv_p.deger} – {dv_p.etiket}")

    if gun >= 365:
        brut_ham = esas * Decimal(gun) / Decimal(365)
        damga_ham = damga_vergisi(brut_ham, dv_p.deger)
    else:
        brut_ham = damga_ham = Decimal(0)
    net_ham = brut_ham - damga_ham
    s.aciklamalar.append(f"Brüt kıdem = {tl(esas)} × {gun} / 365 = {tl(brut_ham)} TL.")
    s.aciklamalar.append(f"Damga vergisi = brüt × {dv_p.deger} = {tl(damga_ham)} TL. Gelir vergisinden müstesna (GVK m.25/7).")
    s.aciklamalar.append("Net, yuvarlanmamış brüt ve damga farkından kuruşa yuvarlanır (K-03).")

    s.ekle("hizmet_gun", "Hizmet günü", Decimal(gun))
    s.ekle("kidem_esas_aylik", "Esas aylık ücret", yuvarla(esas))
    s.ekle("kidem_brut", "Brüt kıdem tazminatı", yuvarla(brut_ham))
    s.ekle("kidem_damga", "Damga vergisi", yuvarla(damga_ham))
    s.ekle("kidem_net", "Net kıdem tazminatı", yuvarla(net_ham))
    if yuvarla(brut_ham) - yuvarla(damga_ham) != yuvarla(net_ham):
        s.aciklamalar.append("Not: Yuvarlama nedeniyle brüt − damga ile net arasında 1 kuruş fark görünebilir.")
    return s
