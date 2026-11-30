"""KABUL TESTLERİ – Hesap motoru (örnek dosya).

Özgün kabul rakamları 'tarih farkı' sayımıyla üretilmiştir; bu testler o yöntemi açıkça seçer.
Varsayılan yöntem (başlangıç dahil, K-01) için güncel rakamlar en alttaki testlerdedir.
"""
from datetime import date
from decimal import Decimal as D

import pytest

from seua.cekirdek.tarih import GunSayimi, gun_sayisi, yil_ay_gun
from seua.hesap.ihbar import IhbarGirdisi, ihbar_hesapla
from seua.hesap.kidem import KidemGirdisi, kidem_hesapla
from seua.hesap.taksit import taksitlere_bol

GIRIS, CIKIS = date(2023, 10, 14), date(2026, 8, 7)
FARK = GunSayimi.FARK
AYLIK_GIYDIRILMIS = D("73729.87")   # günlük 2.457,66 TL (K-02)


def test_hizmet_suresi():
    assert gun_sayisi(GIRIS, CIKIS, FARK) == 1028
    assert str(yil_ay_gun(GIRIS, CIKIS, FARK)) == "2 yıl 9 ay 24 gün"


def test_kidem(param):
    s = kidem_hesapla(KidemGirdisi(GIRIS, CIKIS, AYLIK_GIYDIRILMIS, FARK), param)
    assert s.kalemler["hizmet_gun"] == 1028
    assert abs(s.kalemler["kidem_brut"] - D("207655.63")) <= D("0.20")
    assert s.kalemler["kidem_damga"] == D("1576.11")
    assert s.kalemler["kidem_net"] == D("206079.53")


def test_ihbar_42_gun(param):
    s = ihbar_hesapla(IhbarGirdisi(GIRIS, CIKIS, AYLIK_GIYDIRILMIS, FARK), param)
    assert s.kalemler["ihbar_gunluk"] == D("2457.66")
    assert s.kalemler["ihbar_gun"] == 42
    assert s.kalemler["ihbar_brut"] == D("103221.72")
    assert not s.uyarilar


def test_ihbar_28_gun_girilirse_uyari(param):
    s = ihbar_hesapla(IhbarGirdisi(GIRIS, CIKIS, AYLIK_GIYDIRILMIS, FARK, girilen_gun=28), param)
    assert any("42 gün" in u and "28 gün" in u for u in s.uyarilar)


def test_uc_taksite_bolusturme():
    satirlar = taksitlere_bol([("kidem", D("206079.53")), ("ek_odeme", D("57980.47"))], 3, toplam=D("264060.00"))
    assert [s.paylar["kidem"] for s in satirlar] == [D("68693.18"), D("68693.18"), D("68693.17")]
    assert [s.paylar["ek_odeme"] for s in satirlar] == [D("19326.82"), D("19326.82"), D("19326.83")]
    assert all(s.tutar == D("88020.00") for s in satirlar)


# --- Varsayılan yöntem: başlangıç dahil (K-01) ---------------------------------

def test_varsayilan_baslangic_dahil(param):
    assert gun_sayisi(GIRIS, CIKIS) == 1029
    assert str(yil_ay_gun(GIRIS, CIKIS)) == "2 yıl 9 ay 25 gün"
    s = kidem_hesapla(KidemGirdisi(GIRIS, CIKIS, AYLIK_GIYDIRILMIS), param)
    assert s.kalemler["hizmet_gun"] == 1029
    assert s.kalemler["kidem_brut"] == D("207857.63")
    assert s.kalemler["kidem_damga"] == D("1577.64")
    assert s.kalemler["kidem_net"] == D("206279.99")
    i = ihbar_hesapla(IhbarGirdisi(GIRIS, CIKIS, AYLIK_GIYDIRILMIS), param)
    assert i.kalemler["ihbar_gun"] == 42 and i.kalemler["ihbar_brut"] == D("103221.72")


def test_varsayilan_taksit_bolusturme():
    satirlar = taksitlere_bol([("kidem", D("206279.99")), ("ek_odeme", D("57780.01"))], 3, toplam=D("264060.00"))
    assert [s.paylar["kidem"] for s in satirlar] == [D("68760.00"), D("68760.00"), D("68759.99")]
    assert [s.paylar["ek_odeme"] for s in satirlar] == [D("19260.00"), D("19260.00"), D("19260.01")]
    assert all(s.tutar == D("88020.00") for s in satirlar)
