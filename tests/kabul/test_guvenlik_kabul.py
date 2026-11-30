"""KABUL TESTLERİ – Güvenlik."""
import socket
import sqlite3

import pytest

from seua.belge.psodonim.kalinti import denetle
from seua.belge.psodonim.kodlama import kodla
from seua.cekirdek import ag_kilidi
from seua.cekirdek.kasa import Kasa, KasaKilitli, ParolaHatali
from seua.kopru.paket import BelgeParcasi, PaketIstegi
from seua.kopru.pano import KopyalamaEngellendi, PanoKoprusu
from seua.promptlar.depo import PromptDeposu
from tests.conftest import ORNEK_AD, ORNEK_BELGE, ORNEK_EPOSTA, ORNEK_IBAN, ORNEK_TCKN


def _kopru(con, kasa, klasor, pano):
    return PanoKoprusu(con, PromptDeposu(klasor), kasa, pano.append)


def _istek(metin):
    return PaketIstegi("P05", 1, {"hesap_turu": "kıdem"}, [("İ-1", "İşçi")], [BelgeParcasi("Protokol.pdf", 1, metin)])


def test_psodonimli_pakette_kisisel_veri_yok(con, kasa, ornek_eslemeler, prompt_klasoru):
    for e in ornek_eslemeler:
        kasa.esleme_kaydet(e)
    kodlu = kodla(ORNEK_BELGE, kasa.eslemeler(1))
    for yasak in (ORNEK_TCKN, "Yunus Emre'nin", "Yunus", "Kaya'ya", "yunus.emre", "0006 1005"):
        assert yasak not in kodlu, yasak
    assert "İ-1'nin" in kodlu and "[KİMLİK_001]" in kodlu and "264.060,00 TL" in kodlu
    pano: list[str] = []
    kopru = _kopru(con, kasa, prompt_klasoru, pano)
    paket = kopru.paket_hazirla(_istek(kodlu))
    assert paket.kalinti.temiz, [b.__dict__ for b in paket.kalinti.bulgular]
    kopru.gonder(paket)
    assert pano and ORNEK_TCKN not in pano[0]


@pytest.mark.parametrize("sizinti,tur", [
    (ORNEK_TCKN, "TCKN"),
    ("10 000 000 146", "TCKN"),
    (ORNEK_IBAN, "IBAN"),
    ("Yunus Emre'nin", "Özgün değer"),
    ("YUNUS EMRE’NİN", "Özgün değer"),
    ("Y. Kaya", "Özgün değer"),
    ("kullanıcı adı: yekaya", "Özgün değer"),
    (ORNEK_EPOSTA, "E-posta"),
    ("0532 111 22 33", "Telefon"),
])
def test_kalinti_varsa_kopyalama_engellenir(con, kasa, ornek_eslemeler, prompt_klasoru, sizinti, tur):
    for e in ornek_eslemeler:
        kasa.esleme_kaydet(e)
    kodlu = kodla(ORNEK_BELGE, kasa.eslemeler(1)) + f"\nNot: {sizinti}\n"
    pano: list[str] = []
    kopru = _kopru(con, kasa, prompt_klasoru, pano)
    paket = kopru.paket_hazirla(_istek(kodlu))
    assert not paket.kopyalanabilir
    assert any(b.tur.startswith(tur) for b in paket.kalinti.bulgular if b.engelleyici)
    with pytest.raises(KopyalamaEngellendi):
        kopru.gonder(paket)
    assert pano == []
    kayit = con.execute("SELECT icerik, sonuc FROM kopru_kaydi").fetchone()
    assert kayit["sonuc"] == "kalinti_engellendi" and sizinti not in kayit["icerik"]


def test_esleme_tablosu_parolasiz_okunamaz(tmp_path, ornek_eslemeler):
    yol = tmp_path / "kasa.db"
    k = Kasa(yol)
    k.kur("cok-gizli-ana-parola")
    for e in ornek_eslemeler:
        k.esleme_kaydet(e)
    k.kilitle()
    with pytest.raises(KasaKilitli):
        k.eslemeler(1)
    with pytest.raises(ParolaHatali):
        Kasa(yol).ac("yanlis-parola-123")
    ham = yol.read_bytes()
    for deger in (ORNEK_TCKN, "Yunus", ORNEK_IBAN.replace(" ", ""), "ornekfirma"):
        assert deger.encode() not in ham
    satirlar = sqlite3.connect(yol).execute("SELECT veri FROM esleme").fetchall()
    assert all(ORNEK_AD.encode() not in s[0] for s in satirlar)
    k2 = Kasa(yol)
    k2.ac("cok-gizli-ana-parola")
    assert {e.deger for e in k2.eslemeler(1)} >= {ORNEK_AD, ORNEK_TCKN}


@pytest.fixture
def ag_kilitli():
    ag_kilidi.etkinlestir()
    yield
    ag_kilidi.devre_disi()


def test_ag_kilidi_baglantiyi_engeller(ag_kilitli):
    with pytest.raises(ag_kilidi.AgErisimiEngellendi):
        socket.create_connection(("127.0.0.1", 80), timeout=1)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(ag_kilidi.AgErisimiEngellendi):
            s.connect(("93.184.216.34", 443))
    finally:
        s.close()
    with pytest.raises(ag_kilidi.AgErisimiEngellendi):
        socket.getaddrinfo("example.com", 443)


def test_tam_akis_ag_kilidi_altinda(ag_kilitli, con, kasa, ornek_eslemeler, prompt_klasoru):
    """Paket → kopyala → yanıt akışı, soketler engelliyken hatasız tamamlanmalı (ağ isteği yok)."""
    for e in ornek_eslemeler:
        kasa.esleme_kaydet(e)
    pano: list[str] = []
    kopru = _kopru(con, kasa, prompt_klasoru, pano)
    paket = kopru.paket_hazirla(_istek(kodla(ORNEK_BELGE, kasa.eslemeler(1))))
    kid = kopru.gonder(paket)
    yanit = 'Kalıntı tespit edilmedi.\n```json\n{"modul":"P05","kalinti_kontrolu":"temiz","bulgular":[],' \
            '"sureler":[],"eksik_belgeler":[],"hesap_kalemleri":[{"kod":"kidem_brut","tutar":207655.63}]}\n```'
    assert kopru.yanit_isle(paket, yanit, kid).basarili
