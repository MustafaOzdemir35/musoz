import ast
from pathlib import Path

import pytest

from seua.belge.psodonim.kalinti import denetle, iban_gecerli, tckn_gecerli
from seua.belge.psodonim.kodlama import KodUretici
from seua.belge.psodonim.metin import tr_kucuk
from seua.kopru.paket import bol

KAYNAK = Path(__file__).resolve().parents[1] / "seua"
YASAK_MODULLER = {"requests", "urllib", "urllib3", "http", "httpx", "aiohttp", "ftplib", "smtplib",
                  "telnetlib", "xmlrpc", "websocket", "websockets", "PySide6.QtNetwork", "PySide6.QtWebEngineCore",
                  "PySide6.QtWebEngineWidgets", "anthropic", "openai"}


def test_kaynak_kodda_ag_kutuphanesi_yok():
    for dosya in KAYNAK.rglob("*.py"):
        agac = ast.parse(dosya.read_text(encoding="utf-8"))
        for dugum in ast.walk(agac):
            adlar = []
            if isinstance(dugum, ast.Import):
                adlar = [a.name for a in dugum.names]
            elif isinstance(dugum, ast.ImportFrom) and dugum.module:
                adlar = [dugum.module] + [f"{dugum.module}.{a.name}" for a in dugum.names]
            for ad in adlar:
                kok = ad.split(".")[0]
                assert kok not in YASAK_MODULLER and ad not in YASAK_MODULLER, f"{dosya}: {ad}"
                if kok == "socket":
                    assert dosya.name == "ag_kilidi.py", f"{dosya}: socket yalnızca ağ kilidinde kullanılabilir"


def test_tckn_ve_iban_algoritmasi():
    assert tckn_gecerli("10000000146")
    assert not tckn_gecerli("10000000147")
    assert not tckn_gecerli("01234567890")
    assert iban_gecerli("TR33 0006 1005 1978 6457 8413 26")
    assert not iban_gecerli("TR34 0006 1005 1978 6457 8413 26")


def test_gecersiz_11_hane_yalniz_uyari():
    r = denetle("Dosya no 12345678901")
    assert r.temiz and r.bulgular and not r.bulgular[0].engelleyici


def test_tutarlar_ve_tarihler_yanlis_pozitif_degil():
    r = denetle("Brüt 207.655,63 TL, damga 1.576,11 TL; 14.10.2023 – 07.08.2026; 264.060,00 TL; İ-1 ve [KİŞİ_001].")
    assert r.temiz and not r.bulgular


def test_turkce_kucuk_harf():
    assert tr_kucuk("YUNUS EMRE’NİN IŞIK") == "yunus emre’nin ışık"


def test_kod_uretici():
    k = KodUretici(["İ-1", "[KİŞİ_001]"])
    assert k.rol_kodu("İ") == "İ-2"
    assert k.rol_kodu("AV") == "AV-1"
    assert k.tur_kodu("KİŞİ") == "[KİŞİ_002]"
    assert k.tur_kodu("DOĞUM_TARİHİ") == "[DOĞUM_TARİHİ_001]"
    with pytest.raises(ValueError):
        k.tur_kodu("ADSOYAD")


def test_bolme():
    metin = "\n".join(f"satır {i} " + "x" * 50 for i in range(100))
    bolumler = bol(metin, sinir=1000)
    assert len(bolumler) > 1
    assert bolumler[0].startswith(f"[Bölüm 1/{len(bolumler)}] Devamı gelecek, şimdilik yanıt verme")
    assert "SON BÖLÜM" in bolumler[-1]
    assert bol("kısa", sinir=1000) == ["kısa"]
