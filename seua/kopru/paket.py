"""Pano paketi oluşturma (a–f sırası) ve bölme."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from seua.belge.psodonim.kalinti import KalintiRaporu

P0_MOD_B_TALIMATI = (
    "Önce aşağıdaki metinde kalıntı kontrolü yap. Kalıntı bulursan yalnızca tabloyu ver ve dur; "
    "bulamazsan 'Kalıntı tespit edilmedi' yazıp göreve geç."
)

YANIT_BICIMI_TALIMATI = (
    "Yanıtının sonuna ```json ... ``` bloğu içinde makine okunur özet ekle. "
    "JSON aşağıdaki şemaya uymalıdır; tutarları sayı olarak (ondalık ayırıcı nokta) yaz, "
    "tarihleri GG.AA.YYYY biçiminde ver. Şemada olmayan alan ekleme."
)

VARSAYILAN_BOLUM_SINIRI = 120_000  # karakter (Ayarlar'dan değiştirilebilir)


def token_tahmini(metin: str) -> int:
    """Türkçe metin için kaba tahmin: ~3 karakter/token."""
    return max(1, round(len(metin) / 3))


@dataclass
class BelgeParcasi:
    belge_adi: str
    sayfa: int | None
    metin: str  # psödonimli metin


@dataclass
class PaketIstegi:
    modul: str
    dosya_id: int | None
    girdiler: dict[str, object] = field(default_factory=dict)
    kodlar: list[tuple[str, str]] = field(default_factory=list)  # (kod, rol) – gerçek bilgi YOK
    belgeler: list[BelgeParcasi] = field(default_factory=list)
    ekler: list[tuple[str, str]] = field(default_factory=list)   # (başlık, metin) – önceki modül sonuçları
    ozel_talimat: str | None = None                               # ör. Nemesis talimatı


@dataclass
class Paket:
    istek: PaketIstegi
    metin: str
    prompt_surumleri: dict[str, str]
    kalinti: KalintiRaporu
    uyarilar: list[str] = field(default_factory=list)
    bolumler: list[str] = field(default_factory=list)
    sema: dict | None = None

    @property
    def karakter(self) -> int:
        return len(self.metin)

    @property
    def token(self) -> int:
        return token_tahmini(self.metin)

    @property
    def ozet_sha256(self) -> str:
        return hashlib.sha256(self.metin.encode("utf-8")).hexdigest()

    @property
    def kopyalanabilir(self) -> bool:
        return self.kalinti.temiz


def _baslik(harf: str, ad: str) -> str:
    return f"\n\n===== ({harf}) {ad} =====\n"


def _girdi_metni(girdiler: dict[str, object]) -> str:
    if not girdiler:
        return "(girdi yok)"
    return "\n".join(f"- {k}: {v}" for k, v in girdiler.items())


def paket_metni_olustur(istek: PaketIstegi, p0_b: str, cekirdek: str, modul_promptu: str,
                        sema: dict | None) -> str:
    parcalar = [
        "===== (a) P0 MOD B – KALINTI KONTROLÜ =====\n" + P0_MOD_B_TALIMATI + ("\n\n" + p0_b if p0_b else ""),
        _baslik("b", "ÇEKİRDEK BLOK") + cekirdek,
        _baslik("c", f"MODÜL {istek.modul}") + (istek.ozel_talimat + "\n\n" if istek.ozel_talimat else "") + modul_promptu,
        _baslik("d", "GİRDİLER VE KOD LİSTESİ") + _girdi_metni(istek.girdiler) + "\n\nKod listesi (kod – rol):\n"
        + ("\n".join(f"- {k} – {r}" for k, r in istek.kodlar) or "(kod yok)"),
    ]
    belge_metni = []
    for b in istek.belgeler:
        etiket = f"[BELGE: {b.belge_adi}" + (f" | Sayfa {b.sayfa}]" if b.sayfa else "]")
        belge_metni.append(f"{etiket}\n{b.metin.strip()}\n[/BELGE]")
    for baslik, metin in istek.ekler:
        belge_metni.append(f"[EK: {baslik}]\n{metin.strip()}\n[/EK]")
    parcalar.append(_baslik("e", "BELGELER (psödonimleştirilmiş)") + ("\n\n".join(belge_metni) or "(belge yok)"))
    sema_metni = json.dumps(sema, ensure_ascii=False, indent=1) if sema else "(şema tanımlı değil)"
    parcalar.append(_baslik("f", "YANIT BİÇİMİ") + YANIT_BICIMI_TALIMATI + "\n\nŞema:\n```json\n" + sema_metni + "\n```")
    return "".join(parcalar).strip() + "\n"


def bol(metin: str, sinir: int = VARSAYILAN_BOLUM_SINIRI) -> list[str]:
    """Paketi satır sınırlarında bölümlere ayırır; tek bölümse [metin] döner."""
    if len(metin) <= sinir:
        return [metin]
    ham: list[str] = []
    gecerli: list[str] = []
    uzunluk = 0
    for satir in metin.splitlines(keepends=True):
        while len(satir) > sinir:  # tek satır sınırı aşıyorsa kes
            if gecerli:
                ham.append("".join(gecerli))
                gecerli, uzunluk = [], 0
            ham.append(satir[:sinir])
            satir = satir[sinir:]
        if uzunluk + len(satir) > sinir and gecerli:
            ham.append("".join(gecerli))
            gecerli, uzunluk = [], 0
        gecerli.append(satir)
        uzunluk += len(satir)
    if gecerli:
        ham.append("".join(gecerli))
    n = len(ham)
    sonuc = []
    for i, govde in enumerate(ham, 1):
        if i < n:
            bas = f"[Bölüm {i}/{n}] Devamı gelecek, şimdilik yanıt verme; yalnızca \"Bölüm {i} alındı\" yaz.\n\n"
        else:
            bas = f"[Bölüm {n}/{n} – SON BÖLÜM] Tüm bölümleri birlikte değerlendirerek şimdi göreve başla.\n\n"
        sonuc.append(bas + govde)
    return sonuc
