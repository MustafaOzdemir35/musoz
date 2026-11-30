"""Yerel kalıntı denetimi. Pano paketi oluşturulmadan önce çalışır; engelleyici bulgu varsa kopyalama yapılamaz."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from seua.belge.psodonim.metin import (ad_varyantlari, ascii_kucuk, kelime_deseni, rakam_birlestir,
                                        sadece_rakam, tr_kucuk)
from seua.cekirdek.kasa import Esleme

KOD_DESENI = re.compile(r"\[[A-ZÇĞİÖŞÜ_]+_\d{3}\]|\b(?:İ|YTK|AV|ARB|T|BK)-\d+\b")


def tckn_gecerli(s: str) -> bool:
    if len(s) != 11 or not s.isdigit() or s[0] == "0":
        return False
    d = [int(c) for c in s]
    if (sum(d[0:9:2]) * 7 - sum(d[1:8:2])) % 10 != d[9]:
        return False
    return sum(d[:10]) % 10 == d[10]


def iban_gecerli(iban: str) -> bool:
    s = re.sub(r"\s", "", iban).upper()
    if not re.fullmatch(r"TR\d{24}", s):
        return False
    yeniden = s[4:] + s[:4]
    sayi = "".join(str(int(c, 36)) for c in yeniden)
    return int(sayi) % 97 == 1


@dataclass
class Bulgu:
    tur: str
    metin: str
    konum: int
    satir: int
    aciklama: str
    engelleyici: bool = True


@dataclass
class KalintiRaporu:
    bulgular: list[Bulgu] = field(default_factory=list)
    izin_verilenler: list[Bulgu] = field(default_factory=list)  # kullanıcının gerekçeyle "yanlış pozitif" dediği

    @property
    def temiz(self) -> bool:
        return not any(b.engelleyici for b in self.bulgular)

    def ozet(self) -> str:
        if self.temiz:
            uyari = [b for b in self.bulgular if not b.engelleyici]
            return "Yerel kalıntı denetimi: TEMİZ" + (f" ({len(uyari)} uyarı)" if uyari else "")
        n = sum(b.engelleyici for b in self.bulgular)
        return f"Yerel kalıntı denetimi: {n} ENGELLEYİCİ BULGU – kopyalama engellendi"


def _satir(metin: str, konum: int) -> int:
    return metin.count("\n", 0, konum) + 1


_TCKN = re.compile(r"(?<!\d)\d{11}(?!\d)")
_IBAN = re.compile(r"TR\s?\d{2}(?:\s?\d){22}", re.IGNORECASE)
_EPOSTA = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+", re.UNICODE)
_TELEFON = re.compile(
    r"(?<![\d,.])(?P<on>(?:\+|00)\s?90[\s.\-]?|0[\s.\-]?)?\(?(?P<alan>[2-5]\d{2})\)?[\s.\-]?\d{3}[\s.\-]?\d{2}[\s.\-]?\d{2}(?![\d,])"
)


def _kodlari_maskele(metin: str) -> str:
    """Kod etiketlerini aynı uzunlukta boşlukla değiştirir (konumlar korunur)."""
    return KOD_DESENI.sub(lambda m: " " * len(m.group()), metin)


def denetle(metin: str, eslemeler: list[Esleme] | None = None,
            izinli: set[tuple[str, str]] | None = None) -> KalintiRaporu:
    """metin: pano paketinin tamamı. eslemeler: dosyanın kasadaki eşlemeleri (açık kasa gerekir).

    izinli: kullanıcının gerekçeyle yanlış pozitif olarak işaretlediği (tür, metin) çiftleri.
    """
    rapor = KalintiRaporu()
    izinli = izinli or set()
    temel = _kodlari_maskele(metin)

    def ekle(tur, bulunan, konum, aciklama, engelleyici=True):
        b = Bulgu(tur, bulunan, konum, _satir(metin, konum), aciklama, engelleyici)
        if (tur, bulunan) in izinli:
            rapor.izin_verilenler.append(b)
        else:
            rapor.bulgular.append(b)

    # 1) TCKN (rakam arası ayırıcılar kaldırılarak). Konum eşlemesi için birleşik metinde arıyoruz.
    birlesik = rakam_birlestir(temel)
    for m in _TCKN.finditer(birlesik):
        if tckn_gecerli(m.group()):
            ekle("TCKN", m.group(), m.start(), "Algoritması geçerli 11 haneli T.C. kimlik numarası")
        else:
            ekle("11 haneli sayı", m.group(), m.start(), "TCKN biçiminde ama algoritması geçersiz", engelleyici=False)

    # 2) IBAN
    for m in _IBAN.finditer(temel):
        gecerli = iban_gecerli(m.group())
        ekle("IBAN", m.group(), m.start(), "TR IBAN" + ("" if gecerli else " (kontrol hanesi geçersiz – yine de engellendi)"))

    # 3) E-posta
    for m in _EPOSTA.finditer(temel):
        ekle("E-posta", m.group(), m.start(), "E-posta adresi")

    # 4) Telefon
    for m in _TELEFON.finditer(temel):
        if m.group("on") or m.group("alan").startswith("5"):
            ekle("Telefon", m.group().strip(), m.start(), "Telefon numarası")

    # 5) Eşleme tablosundaki özgün değerler ve biçimleri
    if eslemeler:
        normal = tr_kucuk(temel)          # tr_kucuk uzunluğu korur (İ→i tek karakter)
        asc = ascii_kucuk(temel)
        rakamli = birlesik
        for e in eslemeler:
            _esleme_tara(e, metin, normal, asc, rakamli, ekle)
    return rapor


_KISI_TURLERI = {"taraf", "KİŞİ"}
_SAYI_TURLERI = {"KİMLİK", "HESAP", "NO", "DOSYA", "İLETİŞİM"}


def _esleme_tara(e: Esleme, metin, normal, asc, rakamli, ekle) -> None:
    aciklama = f"Eşleme tablosundaki {e.kod} değeri ya da biçimi"
    goruldu: set[int] = set()

    def bul(desen: re.Pattern, hedef: str, etiket: str):
        for m in desen.finditer(hedef):
            if m.start() in goruldu:
                continue
            goruldu.add(m.start())
            ekle(f"Özgün değer ({e.kod})", metin[m.start():m.end()] if len(hedef) == len(metin) else m.group(),
                 m.start(), f"{aciklama}: {etiket}")

    degerler = [e.deger, *e.varyantlar]
    if e.tur in _KISI_TURLERI:
        for d in degerler:
            v = ad_varyantlari(d)
            for k in sorted(v["kelime"], key=len, reverse=True):
                bul(kelime_deseni(k), normal, "ad/soyad (ekli biçim dahil)")
            for k in v["kisaltma"]:
                bul(re.compile(rf"(?<!\w){re.escape(k)}"), normal, "baş harfli kısaltma")
            for k in v["ascii"]:
                bul(re.compile(re.escape(k)), asc, "e-posta/kullanıcı adı biçimi")
        return
    for d in degerler:
        rakam = sadece_rakam(d)
        if e.tur in _SAYI_TURLERI and len(rakam) >= 6:
            bul(re.compile(re.escape(rakam)), rakamli, "numara")
            if e.tur == "HESAP" and len(rakam) >= 10:
                bul(re.compile(re.escape(rakam[-10:])), rakamli, "hesap numarasının son 10 hanesi")
        n = tr_kucuk(" ".join(d.split()))
        if len(n) >= 3:
            bul(re.compile(r"\s+".join(re.escape(p) for p in n.split())), normal, "metin")
