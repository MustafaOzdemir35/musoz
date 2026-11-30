from datetime import date
from decimal import Decimal as D

import pytest

from seua.cekirdek.para import metinden_tutar, tl, yuvarla
from seua.cekirdek.tarih import GunSayimi, YilAyGun, ay_ekle, gun_sayisi, yil_ay_gun
from seua.hesap.ihbar import IhbarGirdisi, ihbar_hesapla, ihbar_haftasi
from seua.hesap.izin import yillik_izin_hakki
from seua.hesap.karsilastir import karsilastir
from seua.hesap.kidem import KidemGirdisi, kidem_hesapla
from seua.hesap.parametreler import ParametreYok
from seua.hesap.taksit import taksitlere_bol
from seua.hesap.vergi import gelir_vergisi, tarife_vergisi


@pytest.mark.parametrize("metin,beklenen", [
    ("207.655,63", "207655.63"), ("207655.63", "207655.63"), ("207,655.63", "207655.63"),
    ("264.060", "264060"), ("1.576,11 TL", "1576.11"), ("0.007", "0.007"), ("-12,5", "-12.5"),
])
def test_tutar_okuma(metin, beklenen):
    assert metinden_tutar(metin) == D(beklenen)


def test_tl_bicimi():
    assert tl(D("207655.6339")) == "207.655,63"
    assert yuvarla(D("0.005")) == D("0.01")


def test_baslangic_dahil_secenegi():
    assert gun_sayisi(date(2023, 10, 14), date(2026, 8, 7), GunSayimi.BASLANGIC_DAHIL) == 1029
    assert str(yil_ay_gun(date(2023, 10, 14), date(2026, 8, 7), GunSayimi.BASLANGIC_DAHIL)) == "2 yıl 9 ay 25 gün"


def test_ay_ekle_ay_sonu():
    assert ay_ekle(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert ay_ekle(date(2026, 8, 7), 1) == date(2026, 9, 7)


@pytest.mark.parametrize("y,a,g,hafta", [
    (0, 5, 30, 2), (0, 6, 0, 4), (1, 6, 0, 4), (1, 6, 1, 6), (3, 0, 0, 6), (3, 0, 1, 8), (10, 0, 0, 8),
])
def test_ihbar_haftasi_sinirlar(y, a, g, hafta):
    assert ihbar_haftasi(YilAyGun(y, a, g)) == hafta


def test_tarife_2026(param):
    tarife = param.getir("gv_tarifesi_ucret", date(2026, 8, 7)).deger
    assert tarife_vergisi(D("190000"), tarife) == D("28500")
    assert tarife_vergisi(D("400000"), tarife) == D("70500")
    assert tarife_vergisi(D("1500000"), tarife) == D("367500")
    # 180.000 kümülatif + 103.221,72 ihbar: 10.000 × %15 + 93.221,72 × %20
    assert yuvarla(gelir_vergisi(D("103221.72"), D("180000"), tarife)) == D("20144.34")


def test_ihbar_kumulatif_ve_istisna(param):
    s = ihbar_hesapla(IhbarGirdisi(date(2023, 10, 14), date(2026, 8, 7), D("73729.87"),
                                   onceki_kumulatif_gv_matrahi=D("180000"), gv_istisnasi=D("100")), param)
    assert s.kalemler["ihbar_gv"] == D("20044.34")
    assert s.kalemler["ihbar_damga"] == D("783.45")
    assert s.kalemler["ihbar_net"] == D("103221.72") - D("20044.34") - D("783.45")


def test_kidem_tavan_ust_ucret(param):
    s = kidem_hesapla(KidemGirdisi(date(2023, 10, 14), date(2026, 8, 7), D("90000")), param)
    assert s.kalemler["kidem_esas_aylik"] == D("73729.87")
    assert any("tavanı aşıyor" in u for u in s.uyarilar)


def test_kidem_onceki_donem_tavani(param):
    s = kidem_hesapla(KidemGirdisi(date(2023, 1, 1), date(2026, 3, 31), D("90000")), param)
    assert s.kalemler["kidem_esas_aylik"] == D("64948.77")


def test_kidem_bir_yildan_az(param):
    s = kidem_hesapla(KidemGirdisi(date(2026, 1, 1), date(2026, 8, 7), D("50000")), param)
    assert s.kalemler["kidem_brut"] == 0 and any("1 yıldan az" in u for u in s.uyarilar)


def test_parametre_yoksa_hata(param):
    with pytest.raises(ParametreYok):
        kidem_hesapla(KidemGirdisi(date(2025, 1, 1), date(2027, 3, 1), D("50000")), param)


def test_yeni_donem_uyarisi(param):
    assert param.eksik_donem_uyarilari(date(2026, 11, 30)) == []
    uyarilar = param.eksik_donem_uyarilari(date(2027, 1, 2))
    assert any("kidem_tavani" in u for u in uyarilar) and any("gv_tarifesi_ucret" in u for u in uyarilar)


def test_parametre_cakisma_engellenir(param):
    with pytest.raises(ValueError):
        param.ekle("kidem_tavani", "1", date(2026, 12, 1), date(2027, 1, 31))


def test_izin_hakki():
    assert yillik_izin_hakki(0) == 0
    assert yillik_izin_hakki(5) == 14
    assert yillik_izin_hakki(6) == 20
    assert yillik_izin_hakki(15) == 26
    assert yillik_izin_hakki(2, yas=52) == 20


def test_taksit_ozel_tutarlar_ve_hatalar():
    satirlar = taksitlere_bol([("a", D("100.00")), ("b", D("0.01"))], taksit_tutarlari=[D("50"), D("50.01")])
    assert sum(s.paylar["a"] for s in satirlar) == D("100.00")
    assert sum(s.paylar["b"] for s in satirlar) == D("0.01")
    with pytest.raises(ValueError):
        taksitlere_bol([("a", D("100"))], 2, toplam=D("99"))


def test_karsilastir_motorda_olmayan_kalem():
    f = karsilastir([{"kod": "ek_odeme", "tutar": 10}, {"kod": "kidem_brut", "tutar": "x"}], {"kidem_brut": D(1)})
    assert [x.durum for x in f] == ["motorda_yok", "okunamadi"]
