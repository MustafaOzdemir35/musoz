"""belgeler klasöründeki PDF ve Word dosyalarını okuyup madde madde böler.

Ağ erişimi yoktur; yalnızca yerel dosya okur.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

DESTEKLENEN = {".pdf", ".docx"}

# "MADDE 5 –", "Madde 5-", "Madde 5:", "Ek Madde 2", "Geçici Madde 1", "5. Madde", "Madde 12/A"
_MADDE_RE = re.compile(
    r"^\s*(?:(?P<on>ek|geçici|gecici)\s+)?madde\s+(?P<no>\d+(?:\s*/\s*[a-zçğıöşü])?)\b"
    r"|^\s*(?P<no2>\d+)\s*\.\s*madde\b",
    re.IGNORECASE,
)
# MADDE yapısı olmayan belgelerde "1.", "2.3", "4)" gibi numaralı başlıklar
_NUMARA_RE = re.compile(r"^\s*(?P<no>\d+(?:\.\d+)*)\s*[.)]\s+\S")


@dataclass
class Madde:
    belge: str
    no: str                       # "5", "Geçici 1", "Giriş"
    metin: str
    sayfalar: list[int] = field(default_factory=list)  # yalnızca PDF

    @property
    def etiket(self) -> str:
        ad = self.no if self.no == "Giriş" else f"Madde {self.no}"
        if self.sayfalar:
            ilk, son = min(self.sayfalar), max(self.sayfalar)
            ad += f" (s. {ilk})" if ilk == son else f" (s. {ilk}-{son})"
        return ad


@dataclass
class Belge:
    ad: str
    maddeler: list[Madde]
    uyari: str | None = None


def _satirlar_pdf(yol: Path) -> list[tuple[str, int | None]]:
    import pdfplumber

    satirlar: list[tuple[str, int | None]] = []
    with pdfplumber.open(yol) as pdf:
        for i, sayfa in enumerate(pdf.pages, start=1):
            metin = sayfa.extract_text() or ""
            satirlar += [(s, i) for s in metin.splitlines()]
    return satirlar


def _satirlar_docx(yol: Path) -> list[tuple[str, int | None]]:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    d = docx.Document(str(yol))
    satirlar: list[tuple[str, int | None]] = []
    # Paragraf ve tabloları belgedeki sırasıyla dolaş
    for oge in d.element.body.iterchildren():
        etiket = oge.tag.rsplit("}", 1)[-1]
        if etiket == "p":
            satirlar.append((Paragraph(oge, d).text, None))
        elif etiket == "tbl":
            for satir in Table(oge, d).rows:
                hucreler = []
                for h in satir.cells:
                    t = h.text.strip()
                    if t and (not hucreler or hucreler[-1] != t):  # birleşik hücre tekrarı
                        hucreler.append(t)
                satirlar.append((" | ".join(hucreler), None))
    return satirlar


def _madde_no(satir: str, numara_modu: bool) -> str | None:
    if numara_modu:
        m = _NUMARA_RE.match(satir)
        return m.group("no") if m else None
    m = _MADDE_RE.match(satir)
    if not m:
        return None
    if m.group("no2"):
        return m.group("no2")
    no = re.sub(r"\s+", "", m.group("no")).upper()
    on = m.group("on")
    if on:
        on = "Geçici" if on.lower().startswith("ge") else "Ek"
        return f"{on} {no}"
    return no


def _bol(ad: str, satirlar: list[tuple[str, int | None]]) -> list[Madde]:
    madde_var = any(_MADDE_RE.match(s) for s, _ in satirlar)
    numara_modu = not madde_var
    maddeler: list[Madde] = []
    gecerli = Madde(ad, "Giriş", "")
    parcalar: list[str] = []

    def kapat():
        gecerli.metin = "\n".join(parcalar).strip()
        if gecerli.metin:
            maddeler.append(gecerli)

    for satir, sayfa in satirlar:
        if not satir.strip():
            continue
        no = _madde_no(satir, numara_modu)
        if no is not None:
            kapat()
            gecerli, parcalar = Madde(ad, no, ""), []
        parcalar.append(satir.rstrip())
        if sayfa is not None and sayfa not in gecerli.sayfalar:
            gecerli.sayfalar.append(sayfa)
    kapat()
    return maddeler


def belge_oku(yol: Path) -> Belge:
    uzanti = yol.suffix.lower()
    try:
        satirlar = _satirlar_pdf(yol) if uzanti == ".pdf" else _satirlar_docx(yol)
    except Exception as hata:  # bozuk / şifreli dosya
        return Belge(yol.name, [], f"okunamadı: {hata}")
    maddeler = _bol(yol.name, satirlar)
    if not maddeler:
        neden = "metin çıkarılamadı (taranmış PDF olabilir; OCR'lı sürümünü koyun)" if uzanti == ".pdf" else "boş belge"
        return Belge(yol.name, [], neden)
    return Belge(yol.name, maddeler)


def klasoru_oku(klasor: Path) -> tuple[list[Belge], list[str]]:
    """Klasördeki (alt klasörler dahil) PDF/DOCX dosyalarını okur. (belgeler, uyarılar) döner."""
    belgeler: list[Belge] = []
    uyarilar: list[str] = []
    if not klasor.is_dir():
        return [], [f"Klasör bulunamadı: {klasor}"]
    for yol in sorted(klasor.rglob("*")):
        if not yol.is_file() or yol.name.startswith(("~$", ".")):
            continue
        uzanti = yol.suffix.lower()
        if uzanti == ".doc":
            uyarilar.append(f"{yol.name}: eski .doc biçimi desteklenmiyor, .docx olarak kaydedin")
            continue
        if uzanti not in DESTEKLENEN:
            continue
        belge = belge_oku(yol)
        if belge.uyari:
            uyarilar.append(f"{belge.ad}: {belge.uyari}")
        if belge.maddeler:
            belgeler.append(belge)
    return belgeler, uyarilar
