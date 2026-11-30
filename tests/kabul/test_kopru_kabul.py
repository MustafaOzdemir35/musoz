"""KABUL TESTLERİ – Köprü."""
from datetime import date
from decimal import Decimal as D

import pytest

from seua.cekirdek.tarih import GunSayimi
from seua.hesap.kidem import KidemGirdisi, kidem_hesapla
from seua.kopru.paket import PaketIstegi
from seua.kopru.pano import PanoKoprusu
from seua.kopru.yanit import YanitDurumu
from seua.promptlar.depo import PromptDeposu

GECERLI = """Kalıntı tespit edilmedi.

## Hesap değerlendirmesi
Kıdem tazminatı tavan üzerinden hesaplanmıştır.

```json
{
  "modul": "P05",
  "kalinti_kontrolu": "temiz",
  "bulgular": [{"baslik": "Tavan uygulaması", "aciklama": "Ücret tavana eşit.", "onem": "dusuk", "dayanak": "1475 s.K. m.14"}],
  "sureler": [{"ad": "SGK ayrılış bildirgesi", "son_gun": "17.08.2026"}],
  "eksik_belgeler": [{"belge": "Son 12 ay bordro", "gerekce": "Giydirilmiş ücret teyidi"}],
  "hesap_kalemleri": [
    {"kod": "hizmet_gun", "tutar": 1028},
    {"kod": "kidem_brut", "tutar": 207655.63},
    {"kod": "kidem_damga", "tutar": "1.576,11"},
    {"kod": "kidem_net", "tutar": 206179.53}
  ]
}
```
"""

KALINTILI = """| Kalıntı türü | Metin | Konum |
|---|---|---|
| Ad-soyad | Yunus Emre | Belge 1, s.1 |

Kalıntı bulunduğu için göreve geçilmedi.
"""


@pytest.fixture
def kopru(con, prompt_klasoru):
    return PanoKoprusu(con, PromptDeposu(prompt_klasoru), None, lambda m: None)


@pytest.fixture
def paket(kopru):
    return kopru.paket_hazirla(PaketIstegi("P05", None))


@pytest.fixture
def motor(param):
    return kidem_hesapla(KidemGirdisi(date(2023, 10, 14), date(2026, 8, 7), D("73729.87"), GunSayimi.FARK), param).kalemler


def test_gecerli_json_ayristirilir_ve_fark_raporlanir(kopru, paket, motor):
    s = kopru.yanit_isle(paket, GECERLI, motor_kalemleri=motor)
    assert s.durum == YanitDurumu.JSON_TAMAM
    assert s.veri["sureler"][0]["son_gun"] == "17.08.2026"
    farklar = {f.kod: f for f in s.farklar}
    assert farklar["kidem_brut"].durum == "uyumlu"
    assert farklar["kidem_damga"].durum == "uyumlu"
    assert farklar["hizmet_gun"].durum == "uyumlu"
    assert farklar["kidem_net"].durum == "farkli" and farklar["kidem_net"].fark == D("100.00")
    assert [f.kod for f in s.farklar if f.kirmizi] == ["kidem_net"]


def test_oneriler_onay_bekler(kopru, motor):
    p = kopru.paket_hazirla(PaketIstegi("P05", None))
    p.istek.dosya_id = 1
    kopru.yanit_isle(p, GECERLI, motor_kalemleri=motor)
    durumlar = kopru.con.execute("SELECT tur, durum FROM oneri ORDER BY id").fetchall()
    assert [(d["tur"], d["durum"]) for d in durumlar] == [
        ("bulgu", "bekliyor"), ("sure", "bekliyor"), ("eksik_belge", "bekliyor")]


def test_jsonsuz_yanitta_yeniden_iste_metni(kopru, paket):
    s = kopru.yanit_isle(paket, "Kalıntı tespit edilmedi.\nAnaliz metni, JSON yok.")
    assert s.durum == YanitDurumu.JSON_YOK
    assert s.yeniden_iste_metni and "JSON" in s.yeniden_iste_metni and '"modul"' in s.yeniden_iste_metni


def test_bozuk_json_yeniden_iste(kopru, paket):
    s = kopru.yanit_isle(paket, "Kalıntı tespit edilmedi.\n```json\n{\"modul\": \"P05\",}\n```")
    assert s.durum == YanitDurumu.JSON_HATALI and s.yeniden_iste_metni


def test_semaya_uymayan_json_yeniden_iste(kopru, paket):
    s = kopru.yanit_isle(paket, 'Kalıntı tespit edilmedi.\n```json\n{"modul": "P05", "kalinti_kontrolu": "temiz"}\n```')
    assert s.durum == YanitDurumu.JSON_HATALI
    assert any("bulgular" in h for h in s.hatalar)


def test_kalinti_tablosu_gorev_basarisiz(kopru, paket):
    s = kopru.yanit_isle(paket, KALINTILI)
    assert s.durum == YanitDurumu.KALINTI and not s.basarili
    assert s.kalinti_satirlari[1][1] == "Yunus Emre"
    assert kopru.con.execute("SELECT sonuc FROM kopru_kaydi").fetchone()[0] == "kalinti_raporu"
