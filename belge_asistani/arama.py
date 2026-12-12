"""Belge maddeleri üzerinde yerel, basit anahtar sözcük araması (BM25)."""
from __future__ import annotations

import math
import re
from collections import Counter

from .okuyucu import Belge, Madde

_HARF = str.maketrans("çğıöşüâîû", "cgiosuaiu")
_DURAK = set(
    "ve veya ile ama ancak fakat de da ki mi mı mu mü bir bu şu o için gibi kadar daha en çok az her hangi "
    "ne nasıl neden niçin nedir hangi kim kaç mıdır midir mudur müdür olan olarak olur olup ise ya yani "
    "ben biz sen siz onlar benim bizim var yok mı acaba lütfen hakkında ilgili konusunda".split()
)
_KOK = 5  # Türkçe ekler için sözcüklerin ilk 5 harfiyle eşleşme


def _kucuk(metin: str) -> str:
    return metin.replace("I", "ı").replace("İ", "i").lower()


def sozcukler(metin: str) -> list[str]:
    ham = re.findall(r"[0-9a-zçğıöşüâîû]+", _kucuk(metin))
    return [s.translate(_HARF)[:_KOK] for s in ham if s not in _DURAK and len(s) > 1]


class Dizin:
    def __init__(self, belgeler: list[Belge]):
        self.belgeler = belgeler
        self.maddeler: list[Madde] = [m for b in belgeler for m in b.maddeler]
        self._tf = [Counter(sozcukler(f"{m.belge} {m.metin}")) for m in self.maddeler]
        self._uzunluk = [sum(tf.values()) for tf in self._tf]
        self._ort = (sum(self._uzunluk) / len(self._uzunluk)) if self._uzunluk else 1.0
        df: Counter[str] = Counter()
        for tf in self._tf:
            df.update(tf.keys())
        n = len(self.maddeler)
        self._idf = {s: math.log(1 + (n - d + 0.5) / (d + 0.5)) for s, d in df.items()}

    def ara(self, sorgu: str, en_fazla: int = 8) -> list[tuple[float, Madde]]:
        terimler = set(sozcukler(sorgu))
        k1, b = 1.5, 0.75
        sonuclar = []
        for tf, uzunluk, madde in zip(self._tf, self._uzunluk, self.maddeler):
            puan = 0.0
            for t in terimler:
                f = tf.get(t)
                if f:
                    puan += self._idf[t] * f * (k1 + 1) / (f + k1 * (1 - b + b * uzunluk / self._ort))
            if puan > 0:
                sonuclar.append((puan, madde))
        sonuclar.sort(key=lambda x: -x[0])
        return sonuclar[:en_fazla]

    def madde_bul(self, belge: str, no: str) -> Madde | None:
        belge_k, no_k = _kucuk(belge).strip(), _kucuk(no).replace("madde", "").strip()
        for m in self.maddeler:
            if _kucuk(m.belge) == belge_k or _kucuk(m.belge).rsplit(".", 1)[0] == belge_k:
                if _kucuk(m.no) == no_k:
                    return m
        return None
