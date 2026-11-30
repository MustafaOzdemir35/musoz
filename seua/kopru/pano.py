"""Pano köprüsü: AIBridge'in tek gerçeklemesi (API'siz mod).

Hiçbir şey otomatik gönderilmez: 'gonder' yalnızca panoya yazar; kullanıcı elle yapıştırır.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal

from seua.belge.psodonim.kalinti import denetle
from seua.cekirdek.kasa import Kasa
from seua.hesap.karsilastir import VARSAYILAN_TOLERANS, karsilastir
from seua.kopru.arayuz import AIBridge
from seua.kopru.paket import VARSAYILAN_BOLUM_SINIRI, Paket, PaketIstegi, bol, paket_metni_olustur
from seua.kopru.yanit import YanitDurumu, YanitSonucu, ayristir
from seua.promptlar.depo import PromptDeposu, PromptYok

NEMESIS_TALIMATI = (
    "NEMESIS İNCELEMESİ: Aşağıdaki (e) bölümünde yer alan önceki çıktıyı acımasızca eleştir: "
    "hatalı madde numarası, yanlış hesap, eksik kalem, belgeler arası çelişki, aşırı iddia. "
    "Her eleştiriyi kanıtıyla (belge ve sayfa) ver; övgü yazma."
)


class KopyalamaEngellendi(PermissionError):
    pass


def _sha(metin: str) -> str:
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()


def _json_varsayilan(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    raise TypeError(type(o).__name__)


class PanoKoprusu(AIBridge):
    ad = "pano"

    def __init__(self, con: sqlite3.Connection, prompt_deposu: PromptDeposu, kasa: Kasa | None,
                 pano_yaz: Callable[[str], None], *, bolum_siniri: int = VARSAYILAN_BOLUM_SINIRI,
                 tolerans: Decimal = VARSAYILAN_TOLERANS):
        self.con = con
        self.promptlar = prompt_deposu
        self.kasa = kasa
        self.pano_yaz = pano_yaz
        self.bolum_siniri = bolum_siniri
        self.tolerans = tolerans

    # --- paket -----------------------------------------------------------
    def paket_hazirla(self, istek: PaketIstegi) -> Paket:
        uyarilar: list[str] = []
        surumler: dict[str, str] = {}
        metinler: dict[str, str] = {}
        sema = None
        for kod in ("P00", "CEKIRDEK", istek.modul):
            try:
                p = self.promptlar.getir(kod)
            except PromptYok as exc:
                uyarilar.append(str(exc))
                metinler[kod] = ""
                surumler[kod] = "YOK"
                continue
            metinler[kod] = p.metin
            surumler[kod] = p.surum
            if p.yer_tutucu:
                uyarilar.append(f"{kod} yer tutucu metin içeriyor; asıl prompt setiyle değiştirin.")
            if kod == istek.modul:
                sema = p.sema
        if sema is None:
            uyarilar.append(f"{istek.modul} için JSON şeması bulunamadı.")
        metin = paket_metni_olustur(istek, metinler["P00"], metinler["CEKIRDEK"], metinler[istek.modul], sema)
        eslemeler = []
        if istek.dosya_id is not None:
            if self.kasa is None or not self.kasa.acik:
                raise KopyalamaEngellendi("Kasa kilitli: eşleme tablosu olmadan kalıntı denetimi yapılamaz.")
            eslemeler = self.kasa.eslemeler(istek.dosya_id)
        rapor = denetle(metin, eslemeler)
        paket = Paket(istek, metin, surumler, rapor, uyarilar, bol(metin, self.bolum_siniri), sema)
        if len(paket.bolumler) > 1:
            uyarilar.append(f"Paket uzun ({paket.karakter:,} karakter); {len(paket.bolumler)} bölüme ayrılması önerilir.")
        return paket

    def nemesis_istegi(self, onceki: PaketIstegi, onceki_yanit: str) -> PaketIstegi:
        return PaketIstegi(
            modul=onceki.modul, dosya_id=onceki.dosya_id, girdiler=onceki.girdiler, kodlar=onceki.kodlar,
            belgeler=onceki.belgeler, ekler=[*onceki.ekler, ("Önceki çıktı (eleştirilecek)", onceki_yanit)],
            ozel_talimat=NEMESIS_TALIMATI,
        )

    # --- gönderim (panoya kopyalama) -------------------------------------
    def gonder(self, paket: Paket, bolum: int | None = None) -> int:
        if not paket.kopyalanabilir:
            # Engellenen paketin içeriği kayda yazılmaz (kişisel veri içerir); yalnızca özet ve bulgu türleri.
            self._kaydet(paket, "paket", "[engellendi – içerik saklanmadı]", "kalinti_engellendi",
                         {"bulgu_turleri": sorted({b.tur for b in paket.kalinti.bulgular if b.engelleyici})})
            raise KopyalamaEngellendi(paket.kalinti.ozet())
        metin = paket.metin if bolum is None else paket.bolumler[bolum - 1]
        # Bölümler pakete ait olduğundan ayrıca denetlenir (başlık eklenmiş olabilir).
        if not denetle(metin, self.kasa.eslemeler(paket.istek.dosya_id)
                       if paket.istek.dosya_id is not None and self.kasa else None).temiz:
            raise KopyalamaEngellendi("Bölüm kalıntı denetiminden geçemedi.")
        self.pano_yaz(metin)
        return self._kaydet(paket, "paket", metin, "kopyalandi",
                            {"bolum": bolum, "bolum_sayisi": len(paket.bolumler), "karakter": len(metin),
                             "uyarilar": paket.uyarilar, "kalinti_uyari_sayisi": len(paket.kalinti.bulgular)})

    # --- yanıt -----------------------------------------------------------
    def yanit_isle(self, paket: Paket, yanit_metni: str, paket_kaydi_id: int | None = None,
                   motor_kalemleri: dict[str, Decimal] | None = None) -> YanitSonucu:
        sonuc = ayristir(yanit_metni, paket.istek.modul, paket.sema)
        if sonuc.durum == YanitDurumu.JSON_TAMAM and motor_kalemleri is not None:
            sonuc.farklar = karsilastir(sonuc.veri.get("hesap_kalemleri", []), motor_kalemleri, self.tolerans)
        ayrinti = {
            "hatalar": sonuc.hatalar,
            "farklar": [str(f) for f in sonuc.farklar if f.kirmizi],
            "kalinti_satirlari": sonuc.kalinti_satirlari,
        }
        kid = self._kaydet(paket, "yanit", yanit_metni, sonuc.durum.value, ayrinti, ilgili=paket_kaydi_id)
        if sonuc.durum == YanitDurumu.JSON_TAMAM and paket.istek.dosya_id is not None:
            self.oneriler_olustur(paket.istek.dosya_id, kid, sonuc.veri)
        sonuc.kayit_id = kid
        return sonuc

    def oneriler_olustur(self, dosya_id: int, kopru_id: int, veri: dict) -> int:
        """Bulgular, süreler ve eksik belgeler 'bekliyor' durumunda öneri olarak eklenir.
        Kullanıcı onaylamadan dosya verisi değişmez."""
        n = 0
        for alan, tur in (("bulgular", "bulgu"), ("sureler", "sure"), ("eksik_belgeler", "eksik_belge")):
            for oge in veri.get(alan, []) or []:
                self.con.execute("INSERT INTO oneri(dosya_id, kopru_id, tur, icerik_json) VALUES (?,?,?,?)",
                                 (dosya_id, kopru_id, tur, json.dumps(oge, ensure_ascii=False)))
                n += 1
        self.con.commit()
        return n

    # --- denetim izi -----------------------------------------------------
    def _kaydet(self, paket: Paket, yon: str, icerik: str, sonuc: str, ayrinti: dict,
                ilgili: int | None = None) -> int:
        cur = self.con.execute(
            "INSERT INTO kopru_kaydi(dosya_id, modul, yon, prompt_surumleri, icerik, ozet_sha256, sonuc, "
            "ayrinti_json, ilgili_kayit) VALUES (?,?,?,?,?,?,?,?,?)",
            (paket.istek.dosya_id, paket.istek.modul, yon, json.dumps(paket.prompt_surumleri),
             icerik, paket.ozet_sha256 if yon == "paket" else _sha(icerik), sonuc,
             json.dumps(ayrinti, ensure_ascii=False, default=_json_varsayilan), ilgili),
        )
        self.con.commit()
        return cur.lastrowid


def oneri_karar(con: sqlite3.Connection, oneri_id: int, onay: bool) -> None:
    con.execute("UPDATE oneri SET durum=?, karar_zamani=datetime('now','localtime') WHERE id=?",
                ("onaylandi" if onay else "reddedildi", oneri_id))
    con.commit()
