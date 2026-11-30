"""Resmî tatil takvimi ve iş günü hesabı. Takvim kullanıcı tarafından düzenlenebilir."""
from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path

TATIL_DOSYASI = Path(__file__).resolve().parents[1] / "veri" / "resmi_tatiller.json"


class TatilTakvimi:
    def __init__(self, con: sqlite3.Connection, *, cumartesi_is_gunu: bool = True,
                 yarim_gun_is_gunu: bool = True):
        self.con = con
        self.cumartesi_is_gunu = cumartesi_is_gunu
        self.yarim_gun_is_gunu = yarim_gun_is_gunu

    # --- veri ------------------------------------------------------------
    def baslangic_yukle(self, dosya: Path = TATIL_DOSYASI) -> int:
        if self.con.execute("SELECT COUNT(*) FROM resmi_tatil").fetchone()[0]:
            return 0
        veri = json.loads(Path(dosya).read_text(encoding="utf-8"))
        n = 0
        for yil in veri["sabit_yillar"]:
            for kayit in veri["sabit"]:
                self.ekle(date.fromisoformat(f"{yil}-{kayit[0]}"), kayit[1], bool(kayit[2]) if len(kayit) > 2 else False)
                n += 1
        for kayit in veri["dini"]:
            self.ekle(date.fromisoformat(kayit[0]), kayit[1], bool(kayit[2]) if len(kayit) > 2 else False)
            n += 1
        return n

    def ekle(self, tarih: date, ad: str, yarim_gun: bool = False) -> None:
        self.con.execute("INSERT OR REPLACE INTO resmi_tatil(tarih, ad, yarim_gun) VALUES (?,?,?)",
                         (tarih.isoformat(), ad, int(yarim_gun)))
        self.con.commit()

    def sil(self, tarih: date) -> None:
        self.con.execute("DELETE FROM resmi_tatil WHERE tarih=?", (tarih.isoformat(),))
        self.con.commit()

    def tatil_mi(self, t: date) -> str | None:
        r = self.con.execute("SELECT ad, yarim_gun FROM resmi_tatil WHERE tarih=?", (t.isoformat(),)).fetchone()
        if r is None or (r["yarim_gun"] and self.yarim_gun_is_gunu):
            return None
        return r["ad"]

    def eksik_yil_uyarisi(self, yil: int) -> str | None:
        n = self.con.execute(
            "SELECT COUNT(*) FROM resmi_tatil WHERE tarih LIKE ? AND ad LIKE '%Bayramı %gün%' "
            "AND (ad LIKE 'Ramazan%' OR ad LIKE 'Kurban%')", (f"{yil}-%",)).fetchone()[0]
        if n == 0:
            return f"{yil} yılı için dinî bayram tarihleri girilmemiş; süre hesapları eksik olabilir."
        return None

    # --- hesap -----------------------------------------------------------
    def is_gunu_mu(self, t: date) -> bool:
        if t.weekday() == 6:
            return False
        if t.weekday() == 5 and not self.cumartesi_is_gunu:
            return False
        return self.tatil_mi(t) is None

    def ilk_is_gunu(self, t: date) -> date:
        """t iş günü değilse izleyen ilk iş günü (HMK m.93, TBK m.93 kıyası; K-07)."""
        while not self.is_gunu_mu(t):
            t += timedelta(days=1)
        return t

    def is_gunu_ekle(self, t: date, n: int) -> date:
        """Başlangıç günü sayılmadan n iş günü ileri gider."""
        sayac = 0
        while sayac < n:
            t += timedelta(days=1)
            if self.is_gunu_mu(t):
                sayac += 1
        return t
