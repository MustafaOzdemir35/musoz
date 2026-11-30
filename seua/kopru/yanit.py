"""Yapıştırılan yanıtın ayrıştırılması: kalıntı tablosu, JSON bloğu, şema doğrulaması."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from enum import Enum

import jsonschema

KALINTI_YOK_IFADESI = "kalıntı tespit edilmedi"
_JSON_BLOK = re.compile(r"```json\s*\n?(.*?)```", re.S | re.I)


class YanitDurumu(str, Enum):
    KALINTI = "kalinti_raporu"     # görev başarısız: psödonimleştirmeye dön
    JSON_TAMAM = "json_tamam"
    JSON_YOK = "json_yok"
    JSON_HATALI = "json_hata"


@dataclass
class YanitSonucu:
    durum: YanitDurumu
    ham: str
    veri: dict | None = None
    hatalar: list[str] = field(default_factory=list)
    kalinti_satirlari: list[list[str]] = field(default_factory=list)
    kalinti_beyani: bool = False           # "Kalıntı tespit edilmedi" ifadesi var mı
    yeniden_iste_metni: str | None = None
    farklar: list = field(default_factory=list)   # hesap/karsilastir.Fark
    kayit_id: int | None = None

    @property
    def basarili(self) -> bool:
        return self.durum == YanitDurumu.JSON_TAMAM


def _tr_kucuk(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def _markdown_tablolari(metin: str) -> list[list[list[str]]]:
    tablolar, gecerli = [], []
    for satir in metin.splitlines():
        s = satir.strip()
        if s.startswith("|") and s.count("|") >= 2:
            hucreler = [h.strip() for h in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", h) for h in hucreler if h):
                continue  # ayırıcı satır
            gecerli.append(hucreler)
        elif gecerli:
            tablolar.append(gecerli)
            gecerli = []
    if gecerli:
        tablolar.append(gecerli)
    return tablolar


def kalinti_tablosu_bul(metin: str) -> list[list[str]] | None:
    """JSON bloğu dışındaki ilk 'kalıntı' başlıklı tabloyu döner."""
    govde = _JSON_BLOK.sub("", metin)
    for tablo in _markdown_tablolari(govde):
        baslik = _tr_kucuk(" ".join(tablo[0]))
        if "kalıntı" in baslik or "kalinti" in baslik:
            return tablo
    # Tablo başlığı tablodan hemen önceki satırdaysa
    satirlar = govde.splitlines()
    for i, s in enumerate(satirlar):
        if "kalıntı" in _tr_kucuk(s) and KALINTI_YOK_IFADESI not in _tr_kucuk(s):
            for j in range(i + 1, min(i + 4, len(satirlar))):
                if satirlar[j].strip().startswith("|"):
                    tablolar = _markdown_tablolari("\n".join(satirlar[j:]))
                    if tablolar:
                        return tablolar[0]
    return None


def yeniden_iste_metni(modul: str, sema: dict | None, hata: str) -> str:
    sema_metni = json.dumps(sema, ensure_ascii=False, indent=1) if sema else "(şema yok)"
    return (
        f"Önceki yanıtının sonundaki makine okunur JSON özeti {'eksik' if 'bulunamadı' in hata else 'geçersiz'}. "
        f"({hata})\n"
        f"Lütfen analizi tekrarlamadan, yalnızca {modul} modülünün JSON özetini ```json ... ``` bloğu içinde, "
        f"aşağıdaki şemaya tam uyacak biçimde yeniden ver. Tutarları sayı olarak (ondalık ayırıcı nokta) yaz.\n\n"
        f"Şema:\n```json\n{sema_metni}\n```"
    )


def ayristir(metin: str, modul: str, sema: dict | None) -> YanitSonucu:
    kucuk = _tr_kucuk(metin)
    beyan = KALINTI_YOK_IFADESI in kucuk
    tablo = kalinti_tablosu_bul(metin)
    if tablo is not None and not beyan:
        return YanitSonucu(YanitDurumu.KALINTI, metin, kalinti_satirlari=tablo,
                           hatalar=["Yanıt kalıntı tablosu içeriyor; görev başarısız sayıldı. Psödonimleştirmeye dönün."])

    bloklar = _JSON_BLOK.findall(metin)
    if not bloklar:
        hata = "JSON bloğu bulunamadı"
        return YanitSonucu(YanitDurumu.JSON_YOK, metin, hatalar=[hata], kalinti_beyani=beyan,
                           yeniden_iste_metni=yeniden_iste_metni(modul, sema, hata))
    try:
        veri = json.loads(bloklar[-1])
    except json.JSONDecodeError as exc:
        hata = f"JSON ayrıştırılamadı: satır {exc.lineno}, sütun {exc.colno}: {exc.msg}"
        return YanitSonucu(YanitDurumu.JSON_HATALI, metin, hatalar=[hata], kalinti_beyani=beyan,
                           yeniden_iste_metni=yeniden_iste_metni(modul, sema, hata))
    if sema:
        dogrulayici = jsonschema.Draft202012Validator(sema)
        hatalar = [f"{'/'.join(map(str, e.absolute_path)) or '(kök)'}: {e.message}"
                   for e in sorted(dogrulayici.iter_errors(veri), key=lambda e: list(e.absolute_path))]
        if hatalar:
            return YanitSonucu(YanitDurumu.JSON_HATALI, metin, veri=veri, hatalar=hatalar, kalinti_beyani=beyan,
                               yeniden_iste_metni=yeniden_iste_metni(modul, sema, "; ".join(hatalar[:5])))
    sonuc = YanitSonucu(YanitDurumu.JSON_TAMAM, metin, veri=veri, kalinti_beyani=beyan)
    if not beyan:
        sonuc.hatalar.append("Uyarı: yanıtta 'Kalıntı tespit edilmedi' beyanı bulunamadı.")
    return sonuc
