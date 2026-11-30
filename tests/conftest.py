import shutil
from pathlib import Path

import pytest

from seua.cekirdek.db import baglan
from seua.cekirdek.kasa import Esleme, Kasa
from seua.hesap.parametreler import ParametreDeposu
from seua.sure.takvim import TatilTakvimi

KOK = Path(__file__).resolve().parents[1]

# Örnek (uydurma) kişisel veriler – algoritması geçerli TCKN ve IBAN
ORNEK_TCKN = "10000000146"
ORNEK_IBAN = "TR33 0006 1005 1978 6457 8413 26"
ORNEK_AD = "Yunus Emre Kaya"
ORNEK_EPOSTA = "yunus.emre.kaya@ornekfirma.com.tr"
ORNEK_BELGE = f"""İŞ SÖZLEŞMESİ SONA ERME PROTOKOLÜ
İşçi: {ORNEK_AD} (T.C. Kimlik No: {ORNEK_TCKN})
İletişim: {ORNEK_EPOSTA}, Tel: 0532 111 22 33
Yunus Emre'nin banka hesabı: {ORNEK_IBAN}
Kaya'ya ödenecek toplam tutar 264.060,00 TL olup 3 eşit taksitte ödenecektir.
Giriş tarihi 14.10.2023, çıkış tarihi 07.08.2026.
"""


@pytest.fixture
def con():
    c = baglan(":memory:")
    c.execute("INSERT INTO dosya(id, ad) VALUES (1, '2026/001')")
    yield c
    c.close()


@pytest.fixture
def param(con):
    p = ParametreDeposu(con)
    p.baslangic_yukle()
    return p


@pytest.fixture
def takvim(con):
    t = TatilTakvimi(con)
    t.baslangic_yukle()
    return t


@pytest.fixture
def kasa(tmp_path):
    k = Kasa(tmp_path / "kasa.db")
    k.kur("cok-gizli-ana-parola")
    return k


@pytest.fixture
def ornek_eslemeler():
    return [
        Esleme(1, "İ-1", "taraf", ORNEK_AD, rol="İşçi"),
        Esleme(1, "[KİMLİK_001]", "KİMLİK", ORNEK_TCKN),
        Esleme(1, "[HESAP_001]", "HESAP", ORNEK_IBAN),
        Esleme(1, "[İLETİŞİM_001]", "İLETİŞİM", ORNEK_EPOSTA),
        Esleme(1, "[İLETİŞİM_002]", "İLETİŞİM", "0532 111 22 33"),
    ]


@pytest.fixture
def prompt_klasoru(tmp_path):
    k = tmp_path / "prompts"
    (k / "semalar").mkdir(parents=True)
    (k / "P00.md").write_text("---\nsurum: 2.0\n---\nP0 MOD B kalıntı kontrolü talimatı (test).", encoding="utf-8")
    (k / "cekirdek.md").write_text("---\nsurum: 1.3\n---\nÇekirdek blok (test).", encoding="utf-8")
    for m in ("P05", "P08", "P09"):
        (k / f"{m}.md").write_text(f"---\nsurum: 1.0\n---\n{m} modül promptu (test).", encoding="utf-8")
        shutil.copy(KOK / "prompts" / "semalar" / f"{m}.schema.json", k / "semalar")
    return k
