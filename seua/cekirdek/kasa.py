"""Şifreli kasa (kasa.db): kişi eşleme tablosu ve özgün belge metinleri.

- Anahtar, ana paroladan scrypt + rastgele tuz ile türetilir; diske yazılmaz.
- Her değer Fernet (AES-128-CBC + HMAC-SHA256) ile ayrı ayrı şifrelenir.
- Kasa, hiçbir pano paketine, dışa aktarmaya ya da düz yedeğe girmez.
"""
from __future__ import annotations

import base64
import json
import os
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

_DOGRULAMA = b"SEUA-KASA-v1"
SCRYPT_N = 2**15


class ParolaHatali(Exception):
    pass


class KasaKilitli(Exception):
    pass


@dataclass
class Esleme:
    dosya_id: int
    kod: str                 # İ-1, [KİŞİ_001] ...
    tur: str                 # taraf | KİŞİ | KİMLİK | HESAP | ADRES | İLETİŞİM | ...
    deger: str               # özgün değer
    rol: str | None = None
    varyantlar: list[str] = field(default_factory=list)  # ek/kısaltma biçimleri (kullanıcı ekledikçe)
    id: int | None = None


_SEMA = """
CREATE TABLE IF NOT EXISTS meta (anahtar TEXT PRIMARY KEY, deger BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS esleme (
    id INTEGER PRIMARY KEY, dosya_id INTEGER NOT NULL, kod TEXT NOT NULL,
    veri BLOB NOT NULL, UNIQUE(dosya_id, kod));
CREATE TABLE IF NOT EXISTS belge_ozgun (
    belge_id INTEGER PRIMARY KEY, metin BLOB NOT NULL, dosya BLOB);
"""


def _anahtar_turet(parola: str, tuz: bytes) -> bytes:
    kdf = Scrypt(salt=tuz, length=32, n=SCRYPT_N, r=8, p=1)
    return base64.urlsafe_b64encode(kdf.derive(parola.encode("utf-8")))


class Kasa:
    def __init__(self, yol: str | Path):
        self.yol = str(yol)
        self.con = sqlite3.connect(self.yol)
        self.con.executescript(_SEMA)
        self._f: Fernet | None = None

    # --- kilit -----------------------------------------------------------
    @property
    def kurulu(self) -> bool:
        return self.con.execute("SELECT 1 FROM meta WHERE anahtar='tuz'").fetchone() is not None

    def kur(self, parola: str) -> None:
        if self.kurulu:
            raise RuntimeError("Kasa zaten kurulu.")
        if len(parola) < 10:
            raise ValueError("Ana parola en az 10 karakter olmalı.")
        tuz = os.urandom(16)
        f = Fernet(_anahtar_turet(parola, tuz))
        self.con.execute("INSERT INTO meta VALUES ('tuz', ?)", (tuz,))
        self.con.execute("INSERT INTO meta VALUES ('dogrulama', ?)", (f.encrypt(_DOGRULAMA),))
        self.con.commit()
        self._f = f

    def ac(self, parola: str) -> None:
        tuz = self.con.execute("SELECT deger FROM meta WHERE anahtar='tuz'").fetchone()
        if tuz is None:
            raise RuntimeError("Kasa kurulmamış.")
        f = Fernet(_anahtar_turet(parola, tuz[0]))
        dog = self.con.execute("SELECT deger FROM meta WHERE anahtar='dogrulama'").fetchone()[0]
        try:
            if f.decrypt(dog) != _DOGRULAMA:
                raise ParolaHatali()
        except InvalidToken as exc:
            raise ParolaHatali("Ana parola hatalı.") from exc
        self._f = f

    def kilitle(self) -> None:
        self._f = None

    @property
    def acik(self) -> bool:
        return self._f is not None

    def _fernet(self) -> Fernet:
        if self._f is None:
            raise KasaKilitli("Kasa kilitli; ana parola gerekli.")
        return self._f

    def _sifrele(self, veri: dict) -> bytes:
        return self._fernet().encrypt(json.dumps(veri, ensure_ascii=False).encode("utf-8"))

    def _coz(self, blob: bytes) -> dict:
        return json.loads(self._fernet().decrypt(blob).decode("utf-8"))

    # --- eşleme ----------------------------------------------------------
    def esleme_kaydet(self, e: Esleme) -> int:
        veri = self._sifrele({"tur": e.tur, "deger": e.deger, "rol": e.rol, "varyantlar": e.varyantlar})
        cur = self.con.execute(
            "INSERT INTO esleme(dosya_id, kod, veri) VALUES (?,?,?) "
            "ON CONFLICT(dosya_id, kod) DO UPDATE SET veri=excluded.veri",
            (e.dosya_id, e.kod, veri))
        self.con.commit()
        return cur.lastrowid

    def eslemeler(self, dosya_id: int) -> list[Esleme]:
        sonuc = []
        for rid, kod, blob in self.con.execute(
                "SELECT id, kod, veri FROM esleme WHERE dosya_id=? ORDER BY id", (dosya_id,)):
            v = self._coz(blob)
            sonuc.append(Esleme(dosya_id, kod, v["tur"], v["deger"], v.get("rol"), v.get("varyantlar", []), rid))
        return sonuc

    def esleme_sil(self, dosya_id: int, kod: str) -> None:
        self.con.execute("DELETE FROM esleme WHERE dosya_id=? AND kod=?", (dosya_id, kod))
        self.con.commit()

    # --- özgün belge -----------------------------------------------------
    def belge_kaydet(self, belge_id: int, metin: str, dosya: bytes | None = None) -> None:
        f = self._fernet()
        self.con.execute("INSERT OR REPLACE INTO belge_ozgun VALUES (?,?,?)",
                         (belge_id, f.encrypt(metin.encode("utf-8")), f.encrypt(dosya) if dosya else None))
        self.con.commit()

    def belge_metni(self, belge_id: int) -> str:
        r = self.con.execute("SELECT metin FROM belge_ozgun WHERE belge_id=?", (belge_id,)).fetchone()
        if r is None:
            raise KeyError(belge_id)
        return self._fernet().decrypt(r[0]).decode("utf-8")
