import asyncio
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")
pytest.importorskip("claude_agent_sdk")

from belge_asistani.arama import Dizin
from belge_asistani.asistan import YANIT_YOK, BelgeAsistani, araclari_kur
from belge_asistani.okuyucu import klasoru_oku


def _docx(yol: Path, satirlar: list[str]):
    d = docx.Document()
    for s in satirlar:
        d.add_paragraph(s)
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text = "Kıdem"
    t.rows[0].cells[1].text = "İzin günü"
    d.save(yol)


def _pdf(yol: Path, sayfalar: list[list[str]]):
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    c = canvas.Canvas(str(yol))
    for satirlar in sayfalar:
        y = 800
        for s in satirlar:
            c.drawString(50, y, s)
            y -= 20
        c.showPage()
    c.save()


@pytest.fixture
def klasor(tmp_path):
    _docx(tmp_path / "izin_yonergesi.docx", [
        "PERSONEL İZİN YÖNERGESİ",
        "MADDE 1 – Bu yönerge personelin izinlerini düzenler.",
        "MADDE 2 – Yıllık ücretli izin süresi 1-5 yıl arası kıdemde 14 gündür.",
        "Geçici Madde 1 – 2026 yılı izinleri Aralık sonuna kadar kullanılır.",
    ])
    _pdf(tmp_path / "kiyafet.pdf", [
        ["KIYAFET PROSEDURU", "1. Amac", "Bu prosedur kiyafet kurallarini belirler."],
        ["2. Kurallar", "Personel okulda resmi kiyafet giyer."],
    ])
    (tmp_path / "eski.doc").write_bytes(b"x")
    return tmp_path


def test_maddelere_bolme(klasor):
    belgeler, uyarilar = klasoru_oku(klasor)
    adlar = {b.ad: b for b in belgeler}
    assert any("eski.doc" in u for u in uyarilar)
    izin = [m.no for m in adlar["izin_yonergesi.docx"].maddeler]
    assert izin == ["Giriş", "1", "2", "Geçici 1"]
    kiyafet = adlar["kiyafet.pdf"].maddeler
    assert [m.no for m in kiyafet] == ["Giriş", "1", "2"]
    assert kiyafet[-1].etiket == "Madde 2 (s. 2)"


def test_arama_turkce_ekleri_yakalar(klasor):
    dizin = Dizin(klasoru_oku(klasor)[0])
    puan, madde = dizin.ara("Yıllık izinim kaç gün?")[0]
    assert (madde.belge, madde.no) == ("izin_yonergesi.docx", "2")
    assert dizin.ara("maaş zammı") == []
    assert dizin.madde_bul("izin_yonergesi", "Madde 2").no == "2"


def test_araclar(klasor):
    dizin = Dizin(klasoru_oku(klasor)[0])
    listele, ara, getir = araclari_kur(dizin)
    metin = lambda s: s["content"][0]["text"]
    assert "kiyafet.pdf" in metin(asyncio.run(listele.handler({})))
    assert "izin_yonergesi.docx | Madde 2" in metin(asyncio.run(ara.handler({"sorgu": "yıllık izin"})))
    assert "resmi kiyafet" in metin(asyncio.run(getir.handler({"belge": "kiyafet.pdf", "madde": "2"})))


def test_dayanaksiz_cevap_reddedilir(klasor):
    a = BelgeAsistani(klasor)
    assert a.denetle("Yıllık izin 20 gündür.") == YANIT_YOK
    assert a.denetle("14 gün.\n\nDayanak:\n- izin_yonergesi.docx, Madde 2").startswith("14 gün")
    assert a.denetle(YANIT_YOK) == YANIT_YOK


def test_bos_klasorde_modele_gitmeden_yanit(tmp_path):
    assert asyncio.run(BelgeAsistani(tmp_path).sor("İzin kaç gün?")) == YANIT_YOK
