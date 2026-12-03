"""Psödonimleştirme aracının testleri.  Çalıştırma:  python -m pytest test_psodonim.py"""
import re
import sys
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import ornek_olustur  # noqa: E402
import psodonimlestir as P  # noqa: E402


@pytest.fixture
def ortam(tmp_path):
    liste = ornek_olustur.olustur(tmp_path / "liste.xlsx")
    return liste, tmp_path / "anahtar.key"


def plan(df, **elle):
    return P.plan_olustur(df, elle)


def test_baslik_tespiti():
    beklenen = {"Ad Soyad": ("token", "KISI"), "TC Kimlik No": ("token", "KIMLIK"),
                "Telefon": ("token", "TEL"), "E-posta": ("token", "EPOSTA"),
                "Doğum Tarihi": ("yil5", None), "Maaş": ("aralik", None),
                "Sağlık Raporu": ("sil", None), "Notlar": ("metin", None),
                "İl": ("koru", None), "Departman Adı": ("koru", None), "Sicil No": ("token", "NO")}
    for b, (islem, onek) in beklenen.items():
        kat, i, o = P.baslik_eslestir(b)
        assert (i, o) == (islem, onek), b


def test_icerik_tahmini():
    df = pd.DataFrame({"x": ["a@b.com", "c@d.org", "e@f.net"], "y": ["10000000146"] * 3})
    p = {q["sutun"]: q for q in plan(df)}
    assert p["x"]["onek"] == "EPOSTA"
    assert p["y"]["onek"] == "KIMLIK"


def test_tckn_ve_luhn():
    assert P.tckn_gecerli("10000000146")
    assert not P.tckn_gecerli("10000000147")
    assert P.luhn("4111111111111111")


def test_ayni_kisi_ayni_kimlik():
    ps = P.Psodonimlestirici(b"k" * 32)
    assert ps.token("AHMET YILMAZ", "KISI") == ps.token("Ahmet  Yılmaz", "KISI")
    assert ps.token("0532 111 22 33", "TEL") == ps.token("+90 (532) 1112233", "TEL")
    assert ps.token("x", "KISI") != P.Psodonimlestirici(b"z" * 32).token("x", "KISI")


def test_genellestirme():
    ps = P.Psodonimlestirici(b"k" * 32)
    assert ps.yil5("12.03.1987") == "1985-1989"
    assert ps.yil(pd.Timestamp("1990-01-02")) == 1990
    assert ps.aralik(39, yas=True) == "35-39"
    assert ps.aralik("23.456") == "20.000-29.999"
    assert ps.posta("34710") == "34***"


def test_yas_varsa_dogum_tarihi_silinir_il_varsa_posta_kodu_silinir():
    df = pd.DataFrame({"Doğum Tarihi": ["1990"], "Yaş": [35], "İl": ["Adana"], "Posta Kodu": ["01100"]})
    p = {q["sutun"]: q["islem"] for q in plan(df)}
    assert p["Doğum Tarihi"] == "sil" and p["Posta Kodu"] == "sil"


def test_notlarda_isim_ve_iletisim():
    ps = P.Psodonimlestirici(b"k" * 32)
    ps.isimleri_tanit(["Kemal Arslan"])
    m = ps.metin("Kemal Arslan aradı, tel 0532 111 22 33, mail k@x.com. Sayın Kaya ve Ayşe Hanım da vardı.")
    assert "Kemal" not in m and "0532" not in m and "k@x.com" not in m
    assert "Kaya" not in m and "Ayşe" not in m
    assert ps.token("Kemal Arslan", "KISI") in m
    assert "Sayın [İSİM]" in m and "[İSİM] Hanım" in m


def test_bastirma_k_anonimlik_saglar():
    df = pd.DataFrame({"İl": ["A"] * 6 + ["B", "C"], "Cinsiyet": ["K"] * 6 + ["E", "K"]})
    qi, n = P.bastir(df, 5)
    assert n > 0
    r = P.risk_analizi(qi, 5)
    # bastırılan kayıtlar yalnızca '*' içerir, bilgi taşımaz
    riskli = qi[r["riskli"]]
    assert (riskli == P.BASTIRMA).all().all()
    assert (qi.iloc[:6] == df.iloc[:6]).all().all()


def test_uctan_uca_ve_geri_alma(ortam):
    liste, anahtar = ortam
    sayfalar = P.oku(liste)
    planlar = {a: plan(d) for a, d in sayfalar.items()}
    s = P.isle(liste, sayfalar, planlar, anahtar, bastir_ac=True)
    assert s["yeni_anahtar"] and anahtar.exists()

    wb = openpyxl.load_workbook(s["cikti"])
    assert wb.sheetnames == ["Personel", P.BILGI_SAYFASI]
    ws = wb["Personel"]
    basliklar = [c.value for c in ws[1]]
    assert "Sağlık Raporu" not in basliklar and "Posta Kodu" not in basliklar
    assert ws.freeze_panes == "A2" and ws.tables
    metin = " ".join(str(c.value) for row in ws.iter_rows(min_row=2) for c in row if c.value)
    orj = pd.read_excel(liste, dtype=str)
    for col in ("Ad Soyad", "TC Kimlik No", "Telefon", "E-posta"):
        for v in orj[col]:
            assert v not in metin
    # formül gibi görünen not düz metin olarak saklanır
    for row in ws.iter_rows(min_row=2):
        for c in row:
            assert c.data_type != "f"

    # Risk raporu: bastırma sonrası riskli kayıt yok
    rapor = pd.read_excel(s["rapor"], sheet_name="Risk Özeti", dtype=str)
    satir = rapor.set_index("Ölçüt").iloc[:, 0]
    assert satir["Bastırma sonrası riskli kayıt"] == "0"

    # Geri alma
    geri = P.geri_al(s["cikti"], s["eslestirme"])
    g = pd.read_excel(geri, dtype=str)
    for col in ("Ad Soyad", "TC Kimlik No", "Telefon", "E-posta"):
        assert list(g[col]) == list(orj[col]), col


def test_ayni_anahtar_iki_listede_ayni_kimlik(ortam):
    liste, anahtar = ortam
    s1 = P.isle(liste, P.oku(liste), {a: plan(d) for a, d in P.oku(liste).items()}, anahtar,
                cikti=liste.with_name("a.xlsx"))
    s2 = P.isle(liste, P.oku(liste), {a: plan(d) for a, d in P.oku(liste).items()}, anahtar,
                cikti=liste.with_name("b.xlsx"))
    a = pd.read_excel(s1["cikti"])["Ad Soyad"].tolist()
    b = pd.read_excel(s2["cikti"])["Ad Soyad"].tolist()
    assert a == b and not s2["yeni_anahtar"]


def test_geri_donussuz_mod(ortam, tmp_path):
    liste, anahtar = ortam
    s = P.isle(liste, P.oku(liste), {a: plan(d) for a, d in P.oku(liste).items()}, anahtar,
               geri_donussuz=True)
    assert s["eslestirme"] is None and not anahtar.exists()
    assert not list(tmp_path.glob("*ESLESTIRME*"))


def test_csv_girdi_sayilar_sayi_kalir(tmp_path):
    yol = tmp_path / "l.csv"
    yol.write_text("Sıra;Ad Soyad;Telefon;Puan\n1;Ali Kaya;05321112233;7,5\n2;Ayşe Demir;05321112244;8\n",
                   encoding="cp1254")
    sayfalar = P.oku(yol)
    s = P.isle(yol, sayfalar, {a: plan(d) for a, d in sayfalar.items()}, tmp_path / "k.key")
    assert s["cikti"].suffix == ".xlsx"
    ws = openpyxl.load_workbook(s["cikti"]).active
    assert ws["A2"].value == 1 and ws["D2"].value == 7.5
    assert re.fullmatch(r"TEL-[0-9A-F]{10}", ws["C2"].value)


def test_komut_satiri(ortam, capsys):
    liste, anahtar = ortam
    P.main([str(liste), "-y", "-k", str(anahtar), "--bastir", "--sutun", "Unvan=sil"])
    cikti = capsys.readouterr().out
    assert "Psödonim liste" in cikti and "Bastırma" in cikti
    df = pd.read_excel(liste.with_name("liste_psodonim.xlsx"))
    assert "Unvan" not in df.columns
