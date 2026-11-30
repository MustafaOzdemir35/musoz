"""Dönemsel parametreler. Hesap, OLAY TARİHİNDE geçerli değeri kullanır (İlke 5)."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from seua.cekirdek.para import D

BASLANGIC_DOSYASI = Path(__file__).resolve().parents[1] / "veri" / "parametreler_baslangic.json"


class ParametreYok(LookupError):
    pass


@dataclass(frozen=True)
class Parametre:
    id: int
    ad: str
    deger: object  # Decimal ya da tarife listesi [(üst_sınır|None, oran)]
    baslangic: date
    bitis: date | None
    kaynak: str | None
    kaynak_url: str | None
    dogrulandi: bool

    @property
    def etiket(self) -> str:
        isaret = "" if self.dogrulandi else " [DOĞRULANMADI]"
        return f"{self.ad} ({self.baslangic:%d.%m.%Y}–{self.bitis:%d.%m.%Y}){isaret}" if self.bitis else (
            f"{self.ad} ({self.baslangic:%d.%m.%Y}'den itibaren){isaret}"
        )


def _coz(satir: sqlite3.Row) -> Parametre:
    if satir["tur"] == "tarife":
        deger = [(None if u is None else D(u), D(o)) for u, o in json.loads(satir["deger"])]
    elif satir["tur"] == "metin":
        deger = satir["deger"]
    else:
        deger = D(satir["deger"])
    return Parametre(
        id=satir["id"],
        ad=satir["ad"],
        deger=deger,
        baslangic=date.fromisoformat(satir["baslangic"]),
        bitis=date.fromisoformat(satir["bitis"]) if satir["bitis"] else None,
        kaynak=satir["kaynak"],
        kaynak_url=satir["kaynak_url"],
        dogrulandi=bool(satir["dogrulandi"]),
    )


class ParametreDeposu:
    def __init__(self, con: sqlite3.Connection):
        self.con = con

    # --- okuma -----------------------------------------------------------
    def getir(self, ad: str, tarih: date) -> Parametre:
        satirlar = self.con.execute(
            "SELECT * FROM parametre WHERE ad=? AND baslangic<=? AND (bitis IS NULL OR bitis>=?) "
            "ORDER BY baslangic DESC, id DESC",
            (ad, tarih.isoformat(), tarih.isoformat()),
        ).fetchall()
        if not satirlar:
            raise ParametreYok(
                f"'{ad}' parametresinin {tarih:%d.%m.%Y} tarihinde geçerli değeri yok. "
                "Parametreler ekranından ekleyin."
            )
        return _coz(satirlar[0])

    def deger(self, ad: str, tarih: date) -> Decimal:
        return self.getir(ad, tarih).deger  # type: ignore[return-value]

    def tumu(self) -> list[Parametre]:
        return [_coz(s) for s in self.con.execute("SELECT * FROM parametre ORDER BY ad, baslangic")]

    # --- yazma -----------------------------------------------------------
    def ekle(self, ad: str, deger, baslangic: date, bitis: date | None = None, *, tur: str = "sayi",
             donem: str = "sabit", kaynak: str | None = None, kaynak_url: str | None = None,
             dogrulandi: bool = False, aciklama: str | None = None) -> int:
        if tur == "tarife":
            metin = json.dumps([[None if u is None else str(u), str(o)] for u, o in deger])
        else:
            metin = str(deger)
        cakisan = self.con.execute(
            "SELECT id FROM parametre WHERE ad=? AND baslangic<=? AND (bitis IS NULL OR bitis>=?)",
            (ad, (bitis or date.max).isoformat(), baslangic.isoformat()),
        ).fetchall()
        if cakisan:
            raise ValueError(f"'{ad}' için bu dönemle çakışan kayıt var (id={[c['id'] for c in cakisan]}).")
        cur = self.con.execute(
            "INSERT INTO parametre(ad, deger, tur, baslangic, bitis, donem, kaynak, kaynak_url, dogrulandi, aciklama)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (ad, metin, tur, baslangic.isoformat(), bitis.isoformat() if bitis else None, donem,
             kaynak, kaynak_url, int(dogrulandi), aciklama),
        )
        self.con.commit()
        return cur.lastrowid

    def guncelle(self, pid: int, *, deger=None, kaynak: str | None = None, kaynak_url: str | None = None,
                 dogrulandi: bool | None = None) -> None:
        satir = self.con.execute("SELECT * FROM parametre WHERE id=?", (pid,)).fetchone()
        if satir is None:
            raise ParametreYok(pid)
        alanlar, degerler = [], []
        if deger is not None:
            alanlar.append("deger=?")
            degerler.append(json.dumps(deger) if satir["tur"] == "tarife" else str(deger))
        for ad, d in (("kaynak", kaynak), ("kaynak_url", kaynak_url)):
            if d is not None:
                alanlar.append(f"{ad}=?")
                degerler.append(d)
        if dogrulandi is not None:
            alanlar.append("dogrulandi=?")
            degerler.append(int(dogrulandi))
        if alanlar:
            self.con.execute(f"UPDATE parametre SET {', '.join(alanlar)} WHERE id=?", (*degerler, pid))
            self.con.commit()

    def baslangic_yukle(self, dosya: Path = BASLANGIC_DOSYASI) -> int:
        """Boş veritabanına başlangıç değerlerini yükler. Zaten kayıt varsa dokunmaz."""
        if self.con.execute("SELECT COUNT(*) FROM parametre").fetchone()[0]:
            return 0
        veri = json.loads(Path(dosya).read_text(encoding="utf-8"))
        for p in veri["parametreler"]:
            self.ekle(
                p["ad"], p["deger"], date.fromisoformat(p["baslangic"]),
                date.fromisoformat(p["bitis"]) if p.get("bitis") else None,
                tur=p.get("tur", "sayi"), donem=p.get("donem", "sabit"), kaynak=p.get("kaynak"),
                kaynak_url=p.get("kaynak_url"), dogrulandi=p.get("dogrulandi", False),
                aciklama=p.get("aciklama"),
            )
        return len(veri["parametreler"])

    # --- uyarılar --------------------------------------------------------
    def eksik_donem_uyarilari(self, bugun: date) -> list[str]:
        """Dönemsel parametrelerden bugünü kapsayan kaydı olmayanlar için uyarı üretir."""
        uyarilar = []
        adlar = [r["ad"] for r in self.con.execute(
            "SELECT DISTINCT ad FROM parametre WHERE donem IN ('yillik','alti_aylik')")]
        for ad in adlar:
            try:
                self.getir(ad, bugun)
            except ParametreYok:
                uyarilar.append(f"Yeni dönem başladı ancak '{ad}' için {bugun:%d.%m.%Y} tarihini kapsayan değer girilmedi.")
        return uyarilar

    def dogrulanmamislar(self) -> list[Parametre]:
        return [p for p in self.tumu() if not p.dogrulandi]
