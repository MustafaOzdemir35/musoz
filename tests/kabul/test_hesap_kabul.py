"""KABUL TESTLERİ – Hesap motoru (örnek dosya)."""
from datetime import date
from decimal import Decimal as D

import pytest

from seua.cekirdek.tarih import gun_sayisi, yil_ay_gun
from seua.hesap.ihbar import IhbarGirdisi, ihbar_hesapla
from seua.hesap.kidem import KidemGirdisi, kidem_hesapla
from seua.hesap.taksit import taksitlere_bol

GIRIS, CIKIS = date(2023, 10, 14), date(2026, 8, 7)
AYLIK_GIYDIRILMIS = D("73729.87")   # günlük 2.457,66 TL (K-02)


def test_hizmet_suresi():
    assert gun_sayisi(GIRIS, CIKIS) == 1028
    assert str(yil_ay_gun(GIRIS, CIKIS)) == "2 yıl 9 ay 24 gün"


def test_kidem(param):
    s = kidem_hesapla(KidemGirdisi(GIRIS, CIKIS, AYLIK_GIYDIRILMIS), param)
    assert s.kalemler["hizmet_gun"] == 1028
    assert abs(s.kalemler["kidem_brut"] - D("207655.63")) <= D("0.20")
    assert s.kalemler["kidem_damga"] == D("1576.11")
    assert s.kalemler["kidem_net"] == D("206079.53")


def test_ihbar_42_gun(param):
    s = ihbar_hesapla(IhbarGirdisi(GIRIS, CIKIS, AYLIK_GIYDIRILMIS), param)
    assert s.kalemler["ihbar_gunluk"] == D("2457.66")
    assert s.kalemler["ihbar_gun"] == 42
    assert s.kalemler["ihbar_brut"] == D("103221.72")
    assert not s.uyarilar


def test_ihbar_28_gun_girilirse_uyari(param):
    s = ihbar_hesapla(IhbarGirdisi(GIRIS, CIKIS, AYLIK_GIYDIRILMIS, girilen_gun=28), param)
    assert any("42 gün" in u and "28 gün" in u for u in s.uyarilar)


def test_uc_taksite_bolusturme():
    satirlar = taksitlere_bol([("kidem", D("206079.53")), ("ek_odeme", D("57980.47"))], 3, toplam=D("264060.00"))
    assert [s.paylar["kidem"] for s in satirlar] == [D("68693.18"), D("68693.18"), D("68693.17")]
    assert [s.paylar["ek_odeme"] for s in satirlar] == [D("19326.82"), D("19326.82"), D("19326.83")]
    assert all(s.tutar == D("88020.00") for s in satirlar)
