#!/usr/bin/env python3
"""
KVKK Psödonimleştirme Aracı — çekirdek ve komut satırı.

Excel / CSV / TSV / JSON listelerindeki kişisel verileri tespit eder ve
gizli anahtarlı HMAC-SHA256 takma kimliklerle (ör. KISI-6BBD12A0F3) değiştirir.
Tüm işlem bu bilgisayarda yapılır; hiçbir veri dışarı gönderilmez.

Çıktılar (hepsi .xlsx):
  <ad>_psodonim.xlsx                 Paylaşılabilir liste + "KVKK Bilgi" sayfası
  <ad>_RAPOR_<zaman>.xlsx            İşlem kaydı ve risk analizi (PAYLAŞMAYIN)
  <ad>_ESLESTIRME_GIZLI_<zaman>.xlsx Takma kimlik → orijinal değer (GİZLİ)

Kullanım:
  python psodonimlestir.py liste.xlsx
  python psodonimlestir.py liste.csv --bastir --k 5
  python psodonimlestir.py liste.xlsx --sutun "Sicil=token" --sutun "Unvan=sil"
  python psodonimlestir.py liste.xlsx --onizle
  python psodonimlestir.py liste.xlsx --geri-donussuz
  python psodonimlestir.py liste_psodonim.xlsx --geri-al liste_ESLESTIRME_GIZLI_....xlsx

İşlemler:
  token  takma kimlik (aynı değer = aynı kimlik, eşleştirme tablosuyla geri alınabilir)
  maske  kısmi maske (Ah*** Yı****)
  yil    tarihi yıla indir (12.03.1985 → 1985)
  yil5   tarihi 5 yıllık aralığa indir (1985 → 1985-1989)
  aralik sayıyı aralığa indir (yaş 39 → 35-39, maaş 23.456 → 20.000-29.999)
  posta  posta kodunun ilk 2 hanesini bırak (34710 → 34***)
  metin  serbest metin içinde e-posta, telefon, TCKN, IBAN, kart, plaka ve isim ara
  sil    sütunu kaldır
  koru   dokunma
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import math
import os
import re
import secrets
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path

import pandas as pd

SURUM = "2.0"
VARSAYILAN_K = 5
VARSAYILAN_ANAHTAR = Path.home() / "KVKK_Anahtarlar" / "psodonim_anahtar.key"
BILGI_SAYFASI = "KVKK Bilgi"
ISIM_ETIKETI = "[İSİM]"
BASTIRMA = "*"

ISLEMLER = ["token", "maske", "yil", "yil5", "aralik", "posta", "metin", "sil", "koru"]
ISLEM_ACIKLAMA = {
    "token": "Takma kimlik (HMAC-SHA256)",
    "maske": "Kısmi maske",
    "yil": "Yıla indirildi",
    "yil5": "5 yıllık aralığa indirildi",
    "aralik": "Aralığa indirildi",
    "posta": "İlk 2 hane bırakıldı",
    "metin": "Metin içi tarama ve maskeleme",
    "sil": "Sütun kaldırıldı",
    "koru": "Değiştirilmedi",
}

# --------------------------------------------------------------------------- #
#  Yardımcılar
# --------------------------------------------------------------------------- #


def is_blank(v) -> bool:
    if v is None:
        return True
    if isinstance(v, float) and math.isnan(v):
        return True
    try:
        if v is pd.NaT or (not isinstance(v, (str, bytes)) and pd.isna(v)):
            return True
    except (TypeError, ValueError):
        pass
    return isinstance(v, str) and not v.strip()


def tr_kucuk(s: str) -> str:
    """Türkçe kurallarıyla küçük harf (I→ı, İ→i)."""
    return s.replace("I", "ı").replace("İ", "i").lower()


def normalize_header(h) -> str:
    """Başlığı karşılaştırma için sadeleştir: küçük harf, ASCII, tek boşluk."""
    s = tr_kucuk(str(h))
    s = s.translate(str.maketrans("ıçğöşü", "icgosu"))
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()


def normalize_value(v, onek: str = "") -> str:
    """Aynı kişinin farklı yazımları aynı takma kimliği alsın diye değeri sadeleştir."""
    s = str(v).strip()
    if onek == "TEL":
        d = re.sub(r"\D", "", s)
        return d[-10:] if len(d) >= 10 else d
    if onek in ("KIMLIK", "HESAP", "KART"):
        return re.sub(r"[^0-9A-Za-z]", "", s).upper()
    if onek == "EPOSTA":
        return s.lower()
    if onek == "PLAKA":
        return re.sub(r"\s+", "", s).upper()
    if isinstance(v, float) and v.is_integer():
        s = str(int(v))
    return re.sub(r"\s+", " ", tr_kucuk(s))


def tckn_gecerli(s: str) -> bool:
    if not re.fullmatch(r"[1-9]\d{10}", s or ""):
        return False
    d = [int(c) for c in s]
    if ((sum(d[0:9:2]) * 7 - sum(d[1:8:2])) % 10) != d[9]:
        return False
    return sum(d[:10]) % 10 == d[10]


def luhn(s: str) -> bool:
    d = [int(c) for c in re.sub(r"\D", "", s)]
    if len(d) < 13:
        return False
    toplam = 0
    for i, x in enumerate(reversed(d)):
        if i % 2:
            x *= 2
            if x > 9:
                x -= 9
        toplam += x
    return toplam % 10 == 0


RE_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
RE_IBAN = re.compile(r"\bTR\d{2}\s?(?:\d{4}\s?){5}\d{2}\b", re.IGNORECASE)
RE_KART = re.compile(r"(?<!\d)(?:\d{4}[\s\-]?){3}\d{4}(?!\d)")
RE_TCKN = re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)")
RE_TEL = re.compile(r"(?<![\d+])(?:\+?90[\s\-]?)?(?:0\s?)?\(?[2-5]\d{2}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)")
RE_PLAKA = re.compile(r"\b(?:0[1-9]|[1-7]\d|8[01])\s?[A-ZÇĞİÖŞÜ]{1,3}\s?\d{2,4}\b")
RE_TOKEN = re.compile(r"\b[A-Z0-9]{2,8}-[0-9A-F]{10}\b")

BUYUK = "A-ZÇĞİÖŞÜ"
KUCUK = "a-zçğıöşü"
KELIME = rf"[{BUYUK}][{KUCUK}]+"
RE_HITAP_SONRA = re.compile(rf"\b{KELIME}(?=\s+(?:Bey|Bay|Hanım|Hanim|Bayan|Hoca|Hocam|Abla|Ağabey|Abi)\b)")
RE_HITAP_ONCE = re.compile(rf"\b(Sayın|Sn\.|Bay|Bayan|Dr\.|Av\.|Prof\.|Doç\.|Öğr\.\s?Gör\.)\s+{KELIME}(?:\s+{KELIME})?")

# --------------------------------------------------------------------------- #
#  Sütun tespit kuralları: (anahtar kelimeler, kategori, işlem, takma kimlik öneki)
#  4 harf ve altındaki anahtarlar yalnızca başlığın ilk kelimesiyse eşleşir.
# --------------------------------------------------------------------------- #

KAT_AD = "Ad Soyad"
KAT_DOLAYLI = "Dolaylı Tanımlayıcı"
KAT_KONUM = "Konum (il/ilçe)"
KAT_DOGUM = "Doğum Tarihi"
KAT_YAS = "Yaş"
KAT_POSTA = "Posta Kodu"
KAT_OZEL = "ÖZEL NİTELİKLİ (m.6)"

KURALLAR = [
    (["ad soyad", "adi soyadi", "ad soyadi", "adi soyad", "isim soyisim", "isim soyad", "isim",
      "ad", "adi", "soyad", "soyadi", "soyisim", "full name", "name", "first name", "last name",
      "surname", "personel adi", "calisan adi", "ogrenci adi", "veli adi", "musteri adi",
      "anne adi", "baba adi", "es adi", "yakini"],
     KAT_AD, "token", "KISI"),
    (["tc", "tckn", "tc kimlik", "tc kimlik no", "tc no", "kimlik no", "kimlik numarasi",
      "tc kimlik numarasi", "vkn", "vergi no", "vergi kimlik no", "pasaport", "pasaport no",
      "ehliyet no", "sgk no", "sigorta sicil no", "national id", "id number", "ykn"],
     "TCKN / Kimlik No", "token", "KIMLIK"),
    (["telefon", "tel", "gsm", "cep", "cep telefonu", "cep tel", "ev telefonu", "is telefonu",
      "phone", "mobile", "faks", "fax", "irtibat no"],
     "Telefon", "token", "TEL"),
    (["e posta", "eposta", "email", "e mail", "mail", "mail adresi", "e posta adresi", "kep"],
     "E-posta", "token", "EPOSTA"),
    (["adres", "ev adresi", "is adresi", "ikamet", "ikametgah", "address", "acik adres",
      "mahalle", "sokak", "cadde"],
     "Adres", "token", "ADRES"),
    (["iban", "hesap no", "hesap numarasi", "banka hesabi", "account number"],
     "IBAN / Hesap", "token", "HESAP"),
    (["kart no", "kredi karti", "kart numarasi", "card number"], "Kart No", "token", "KART"),
    (["plaka", "arac plakasi", "plate"], "Plaka", "token", "PLAKA"),
    (["sicil", "sicil no", "personel no", "personel numarasi", "ogrenci no", "okul no",
      "musteri no", "uye no", "hasta no", "dosya no", "kullanici adi", "username", "user id",
      "ip", "ip adresi", "mac adresi", "employee id"],
     "Kayıt/Kullanıcı No", "token", "NO"),
    (["dogum tarihi", "d tarihi", "dogum", "birth date", "birthdate", "date of birth", "dob",
      "dogum yili"],
     KAT_DOGUM, "yil5", None),
    (["dogum yeri", "birth place"], "Doğum Yeri", "token", "YER"),
    (["yas", "age"], KAT_YAS, "aralik", None),
    (["posta kodu", "zip", "zip code", "postal code"], KAT_POSTA, "posta", None),
    (["maas", "ucret", "gelir", "salary", "net maas", "brut maas", "net ucret", "brut ucret"],
     "Maaş/Gelir", "aralik", None),
    (["imza", "fotograf", "foto", "parmak izi", "biyometrik", "signature", "photo"],
     "Biyometrik/Görsel", "sil", None),
    # Özel nitelikli kişisel veriler (KVKK m.6) — varsayılan: sil
    (["din", "mezhep", "irk", "etnik", "siyasi", "parti", "sendika", "dernek uyeligi",
      "vakif uyeligi", "saglik", "saglik raporu", "saglik durumu", "hastalik", "teshis", "tani",
      "ilac", "engel", "engellilik", "engel durumu", "kan grubu", "cinsel", "ceza", "mahkumiyet",
      "sabika", "adli sicil", "guvenlik tedbiri", "kiyafet", "genetik", "religion", "health",
      "diagnosis", "criminal", "rapor"],
     KAT_OZEL, "sil", None),
    (["aciklama", "not", "notlar", "yorum", "mesaj", "sikayet", "talep", "icerik",
      "description", "notes", "comment", "message", "detay", "gorusme notu", "gorusme notlari"],
     "Serbest Metin", "metin", None),
    # Dolaylı tanımlayıcılar: tek başına kişiyi göstermez, birleşince gösterebilir.
    (["il", "sehir", "city", "ilce", "semt", "district", "memleket"], KAT_KONUM, "koru", None),
    (["cinsiyet", "gender", "sex", "departman", "birim", "bolum", "unvan", "gorev", "pozisyon",
      "kadro", "meslek", "medeni durum", "medeni hal", "uyruk", "milliyet", "egitim",
      "egitim durumu", "ogrenim", "ogrenim durumu", "sinif", "sube", "ise giris tarihi",
      "ise giris", "kidem", "cocuk sayisi", "job title", "department", "title"],
     KAT_DOLAYLI, "koru", None),
]

DOLAYLI_KATEGORILER = {KAT_DOLAYLI, KAT_KONUM}
GENELLESTIRME = {"yil", "yil5", "aralik", "posta"}


def baslik_eslestir(header):
    h = normalize_header(header)
    if not h:
        return None
    words = h.split()
    best, best_len = None, 0
    for keys, kat, islem, onek in KURALLAR:
        for k in keys:
            kw = k.split()
            if len(k) <= 4:
                match = words[:len(kw)] == kw
            else:
                match = h == k or any(words[i:i + len(kw)] == kw for i in range(len(words)))
            if match and len(k) > best_len:
                best, best_len = (kat, islem, onek), len(k)
    return best


def icerik_tahmin(seri: pd.Series):
    """Başlık tanınmadıysa içerikten tahmin et."""
    vals = [str(v).strip() for v in seri.dropna().head(200) if not is_blank(v)]
    if not vals:
        return None
    n = len(vals)

    def oran(fn):
        return sum(1 for v in vals if fn(v)) / n

    if oran(lambda v: RE_EMAIL.fullmatch(v)) > 0.6:
        return ("E-posta", "token", "EPOSTA")
    if oran(lambda v: tckn_gecerli(re.sub(r"\D", "", v.split(".")[0]))) > 0.6:
        return ("TCKN / Kimlik No", "token", "KIMLIK")
    if oran(lambda v: RE_IBAN.fullmatch(v)) > 0.6:
        return ("IBAN / Hesap", "token", "HESAP")
    if oran(lambda v: RE_TEL.fullmatch(v)) > 0.6:
        return ("Telefon", "token", "TEL")
    if oran(lambda v: RE_KART.fullmatch(v) and luhn(v)) > 0.6:
        return ("Kart No", "token", "KART")
    if oran(lambda v: len(v) > 25 and (RE_EMAIL.search(v) or RE_TEL.search(v)
                                       or RE_IBAN.search(v))) > 0.05:
        return ("Serbest Metin (kişisel veri içeriyor)", "metin", None)
    return None


# --------------------------------------------------------------------------- #
#  Psödonimleştirici
# --------------------------------------------------------------------------- #

class Psodonimlestirici:
    def __init__(self, anahtar: bytes, eslestirme_tut: bool = True):
        self.anahtar = anahtar
        self.eslestirme_tut = eslestirme_tut
        self.eslestirme: dict[str, tuple[str, str]] = {}  # token -> (orijinal, kategori)
        self._isim_rx = None
        self.isim_sayaci = 0

    # --- tutarlı takma kimlik ---
    def token(self, deger, onek: str = "ID", kategori: str = ""):
        if is_blank(deger):
            return deger
        norm = normalize_value(deger, onek)
        dig = hmac.new(self.anahtar, f"{onek}|{norm}".encode("utf-8"), hashlib.sha256).hexdigest()
        t = f"{onek}-{dig[:10].upper()}"
        if self.eslestirme_tut and t not in self.eslestirme:
            orj = deger
            if isinstance(orj, float) and orj.is_integer():
                orj = int(orj)
            self.eslestirme[t] = (str(orj), kategori)
        return t

    @staticmethod
    def maske(deger):
        if is_blank(deger):
            return deger
        s = str(deger)
        if "@" in s:
            u, d = s.split("@", 1)
            return u[:1] + "***@" + d
        if len(s) <= 4:
            return "*" * len(s)
        if re.fullmatch(r"[\d\s()+\-]+", s):
            dig = re.sub(r"\D", "", s)
            return dig[:4] + "*" * max(len(dig) - 6, 1) + dig[-2:]
        return " ".join(w[:2] + "*" * max(len(w) - 2, 1) for w in s.split())

    @staticmethod
    def _yil_bul(deger):
        if isinstance(deger, (datetime, date, pd.Timestamp)):
            return deger.year
        if isinstance(deger, (int, float)) and 1900 <= deger <= 2100:
            return int(deger)
        s = str(deger).strip()
        m = re.search(r"(19|20)\d{2}", s)
        if m:
            return int(m.group(0))
        try:
            return pd.to_datetime(s, dayfirst=True).year
        except Exception:
            return None

    @classmethod
    def yil(cls, deger):
        if is_blank(deger):
            return deger
        y = cls._yil_bul(deger)
        return y if y else "GEÇERSİZ"

    @classmethod
    def yil5(cls, deger):
        if is_blank(deger):
            return deger
        y = cls._yil_bul(deger)
        if not y:
            return "GEÇERSİZ"
        alt = y // 5 * 5
        return f"{alt}-{alt + 4}"

    @staticmethod
    def _sayi(deger):
        if isinstance(deger, (int, float)) and not isinstance(deger, bool):
            return float(deger)
        s = str(deger).strip().replace("₺", "").replace("TL", "").strip()
        if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", s):
            s = s.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
        return float(s)

    @classmethod
    def aralik(cls, deger, yas: bool = False):
        if is_blank(deger):
            return deger
        try:
            x = cls._sayi(deger)
        except ValueError:
            return "GEÇERSİZ"
        if yas:
            alt = int(x // 5 * 5)
            return f"{alt}-{alt + 4}"
        if x <= 0:
            return "0"
        adim = 10 ** int(math.log10(x))
        alt = int(x // adim * adim)
        return f"{alt:,}-{alt + adim - 1:,}".replace(",", ".")

    @staticmethod
    def posta(deger):
        if is_blank(deger):
            return deger
        d = re.sub(r"\D", "", str(deger).split(".")[0])
        return (d[:2] + "***") if len(d) >= 2 else "***"

    # --- serbest metin ---
    def isimleri_tanit(self, isimler):
        """Listedeki ad-soyadları notların içinde de bulabilmek için kaydet."""
        temiz = sorted({re.sub(r"\s+", " ", str(i).strip()) for i in isimler
                        if not is_blank(i) and len(str(i).strip()) >= 3}, key=len, reverse=True)
        if not temiz:
            self._isim_rx = None
            return
        parcalar = [r"\s+".join(re.escape(w) for w in i.split()) for i in temiz]
        self._isim_rx = re.compile(r"(?<![\w])(" + "|".join(parcalar) + r")(?![\w])", re.IGNORECASE)

    def _isim_etiketi(self, m):
        self.isim_sayaci += 1
        return ISIM_ETIKETI

    def metin(self, deger):
        if is_blank(deger):
            return deger
        s = str(deger)
        s = RE_EMAIL.sub(lambda m: self.token(m.group(0), "EPOSTA", "E-posta (metin)"), s)
        s = RE_IBAN.sub(lambda m: self.token(m.group(0), "HESAP", "IBAN (metin)"), s)

        def kart_ya_da_tckn(m):
            v = m.group(0)
            d = re.sub(r"\D", "", v)
            if luhn(d):
                return self.token(d, "KART", "Kart (metin)")
            return v

        s = RE_KART.sub(kart_ya_da_tckn, s)
        s = RE_TCKN.sub(lambda m: self.token(m.group(0), "KIMLIK", "TCKN (metin)")
                        if tckn_gecerli(m.group(0)) else m.group(0), s)
        s = RE_TEL.sub(lambda m: self.token(m.group(0), "TEL", "Telefon (metin)"), s)
        s = RE_PLAKA.sub(lambda m: self.token(m.group(0), "PLAKA", "Plaka (metin)"), s)
        if self._isim_rx is not None:
            s = self._isim_rx.sub(lambda m: self.token(m.group(0), "KISI", "Ad Soyad (metin)"), s)

        def once(m):
            self.isim_sayaci += 1
            return f"{m.group(1)} {ISIM_ETIKETI}"

        s = RE_HITAP_ONCE.sub(once, s)
        s = RE_HITAP_SONRA.sub(self._isim_etiketi, s)
        return s

    # --- sütun uygula ---
    def uygula(self, seri: pd.Series, islem: str, onek, kategori: str, baslik: str) -> pd.Series:
        if islem == "token":
            return seri.map(lambda v: self.token(v, onek or "ID", kategori))
        if islem == "maske":
            return seri.map(self.maske)
        if islem == "yil":
            return seri.map(self.yil)
        if islem == "yil5":
            return seri.map(self.yil5)
        if islem == "aralik":
            yas = kategori == KAT_YAS or normalize_header(baslik).split()[:1] in (["yas"], ["age"])
            return seri.map(lambda v: self.aralik(v, yas=yas))
        if islem == "posta":
            return seri.map(self.posta)
        if islem == "metin":
            return seri.map(self.metin)
        return seri


# --------------------------------------------------------------------------- #
#  Plan
# --------------------------------------------------------------------------- #

def onek_uret(sutun) -> str:
    return re.sub(r"[^A-Z0-9]", "", normalize_header(sutun).upper())[:8] or "ID"


def plan_olustur(df: pd.DataFrame, elle: dict[str, str] | None = None) -> list[dict]:
    elle_norm = {normalize_header(k): v for k, v in (elle or {}).items()}
    plan = []
    for col in df.columns:
        sonuc = baslik_eslestir(col) or icerik_tahmin(df[col])
        kategori, islem, onek = sonuc if sonuc else ("—", "koru", None)
        p = {"sutun": col, "kategori": kategori, "islem": islem, "onek": onek,
             "kaynak": "otomatik" if sonuc else "—", "not": ""}
        if kategori in DOLAYLI_KATEGORILER:
            p["not"] = "dolaylı tanımlayıcı; k-anonimlik hesabına girer"
        elif islem == "metin":
            p["not"] = "listede olmayan isimler ve sağlık bilgisi kalabilir; kontrol edin"
        plan.append(p)

    kategoriler = {p["kategori"] for p in plan}
    il_var = any(p["kategori"] == KAT_KONUM and normalize_header(p["sutun"]).split()[:1]
                 in (["il"], ["sehir"], ["city"]) for p in plan)
    for p in plan:
        if p["kategori"] == KAT_DOGUM and KAT_YAS in kategoriler:
            p["islem"], p["not"] = "sil", "yaş sütunu var; doğum tarihi yaşı tekrarlar"
        if p["kategori"] == KAT_POSTA and il_var:
            p["islem"], p["not"] = "sil", "il sütunu var; posta kodunun ilk 2 hanesi ili tekrarlar"

    for p in plan:
        key = normalize_header(p["sutun"])
        if key in elle_norm:
            p["islem"], p["kaynak"] = elle_norm[key], "elle"
            if p["islem"] == "token" and not p["onek"]:
                p["onek"] = onek_uret(p["sutun"])
    return plan


def dolayli_mi(p: dict) -> bool:
    if p["islem"] == "sil":
        return False
    return p["kategori"] in DOLAYLI_KATEGORILER or p["islem"] in GENELLESTIRME


def qi_tablosu(df: pd.DataFrame, plan: list[dict], ps: Psodonimlestirici | None = None) -> pd.DataFrame:
    """Dolaylı tanımlayıcı sütunların (genelleştirilmiş hâlleriyle) tablosu."""
    ps = ps or Psodonimlestirici(b"\0" * 32, eslestirme_tut=False)
    cols = {}
    for p in plan:
        if dolayli_mi(p):
            seri = df[p["sutun"]]
            if p["islem"] != "koru":
                seri = ps.uygula(seri, p["islem"], p["onek"], p["kategori"], str(p["sutun"]))
            cols[p["sutun"]] = seri
    return pd.DataFrame(cols, index=df.index)


def _anahtar_serisi(qi: pd.DataFrame) -> pd.Series:
    return qi.apply(lambda r: "\x1f".join("" if is_blank(v) else str(v) for v in r), axis=1)


def risk_analizi(qi: pd.DataFrame, k: int = VARSAYILAN_K) -> dict:
    n = len(qi)
    if qi.shape[1] == 0 or n == 0:
        return {"sutunlar": [], "satir": n, "en_kucuk": n, "riskli_sayi": 0,
                "riskli": pd.Series(False, index=qi.index), "gruplar": []}
    anahtar = _anahtar_serisi(qi)
    sayim = anahtar.value_counts()
    boy = anahtar.map(sayim)
    riskli = boy < k
    gruplar = []
    for a, c in sayim[sayim < k].items():
        gruplar.append((" | ".join(f"{s}={v}" for s, v in zip(qi.columns, a.split("\x1f"))), int(c)))
    return {"sutunlar": list(qi.columns), "satir": n, "en_kucuk": int(boy.min()),
            "riskli_sayi": int(riskli.sum()), "riskli": riskli, "gruplar": gruplar}


def risk_metni(r: dict, k: int = VARSAYILAN_K) -> str:
    if not r["sutunlar"]:
        return "Dolaylı tanımlayıcı sütun yok."
    if r["riskli_sayi"] == 0:
        return (f"✔ k-anonimlik sağlanıyor: her kayıt en az {r['en_kucuk']} kişiyle aynı özellikleri "
                f"paylaşıyor (eşik {k}).")
    return (f"⚠ {r['satir']} kaydın {r['riskli_sayi']} tanesi, {k}'ten az kişiyle paylaşılan bir "
            f"kombinasyonda (en küçük grup: {r['en_kucuk']}). Dolaylı tanımlayıcılar: "
            f"{', '.join(map(str, r['sutunlar']))}. Bir sütunu silin ya da 'Bastır'ı işaretleyin.")


def bastir(qi: pd.DataFrame, k: int = VARSAYILAN_K) -> tuple[pd.DataFrame, int]:
    """Riskli kayıtlarda en ayırt edici sütundan başlayarak değerleri '*' ile gizle."""
    qi = qi.astype(object).copy()
    hucre = 0
    for _ in range(qi.shape[1] + 1):
        r = risk_analizi(qi, k)
        if r["riskli_sayi"] == 0:
            break
        riskli = r["riskli"]
        aday = None
        for c in qi.columns:
            alt = qi.loc[riskli, c]
            acik = alt[alt.map(lambda v: v != BASTIRMA)]
            if acik.empty:
                continue
            fark = acik.map(lambda v: "" if is_blank(v) else str(v)).nunique()
            if aday is None or fark > aday[1]:
                aday = (c, fark)
        if aday is None:
            break
        c = aday[0]
        maske = riskli & qi[c].map(lambda v: v != BASTIRMA)
        hucre += int(maske.sum())
        qi.loc[maske, c] = BASTIRMA
    return qi, hucre


# --------------------------------------------------------------------------- #
#  Dosya okuma
# --------------------------------------------------------------------------- #

def oku(yol: Path) -> dict[str, pd.DataFrame]:
    yol = Path(yol)
    uz = yol.suffix.lower()
    if uz in (".xlsx", ".xlsm", ".xls"):
        sayfalar = pd.read_excel(yol, sheet_name=None, dtype=object)
        return {ad: df for ad, df in sayfalar.items() if ad != BILGI_SAYFASI}
    if uz == ".json":
        return {"veri": pd.read_json(yol, dtype=False)}
    for enc in ("utf-8-sig", "cp1254", "iso-8859-9"):
        try:
            sep = "\t" if uz == ".tsv" else None
            df = pd.read_csv(yol, sep=sep, engine="python", dtype=str, encoding=enc,
                             keep_default_na=False)
            return {"veri": df}
        except UnicodeDecodeError:
            continue
    raise ValueError("Dosyanın karakter kodlaması çözülemedi.")


def _sayiya_cevir(df: pd.DataFrame, sutunlar) -> pd.DataFrame:
    """CSV'den metin olarak gelen sayıları Excel'de sayı olarak yazmak için çevir.
    Başında sıfır olan değerler (telefon, kod) metin kalır."""
    df = df.copy()
    for c in sutunlar:
        if c not in df.columns:
            continue
        vals = [v for v in df[c] if not is_blank(v)]
        if not vals or not all(isinstance(v, str) for v in vals):
            continue
        if not all(re.fullmatch(r"-?(0|[1-9]\d{0,14})([.,]\d+)?", v.strip()) for v in vals):
            continue
        df[c] = df[c].map(lambda v: None if is_blank(v) else
                          (int(v) if re.fullmatch(r"-?\d+", v.strip()) else float(v.strip().replace(",", "."))))
    return df


# --------------------------------------------------------------------------- #
#  Excel yazımı
# --------------------------------------------------------------------------- #

def _hucre_degeri(v):
    if is_blank(v):
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if hasattr(v, "item") and not isinstance(v, (str, bytes)):
        try:
            return v.item()
        except Exception:
            pass
    if isinstance(v, str):
        from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
        return ILLEGAL_CHARACTERS_RE.sub("", v)
    return v


def _sayfa_yaz(ws, df: pd.DataFrame, tablo_adi: str, sari_sutunlar=(), yazdir_yatay=True):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo

    basliklar = []
    for c in df.columns:
        b = str(c) if not is_blank(c) else "Sütun"
        while b in basliklar:
            b += "_"
        basliklar.append(b)
    ws.append(basliklar)
    uzun = set()
    for row in df.itertuples(index=False):
        degerler = [_hucre_degeri(v) for v in row]
        ws.append(degerler)
        r = ws.max_row
        for j, v in enumerate(degerler, start=1):
            if isinstance(v, (datetime, date)):
                ws.cell(row=r, column=j).number_format = (
                    "DD.MM.YYYY" if not isinstance(v, datetime) or (v.hour, v.minute, v.second) == (0, 0, 0)
                    else "DD.MM.YYYY HH:MM")
            if isinstance(v, str):
                hucre = ws.cell(row=r, column=j)
                if v[:1] in ("=", "+", "-", "@"):
                    hucre.data_type = "s"  # formül olarak çalışmasın
                if len(v) > 50:
                    uzun.add(j)

    koyu = PatternFill("solid", fgColor="1F3864")
    sari = PatternFill("solid", fgColor="FFE699")
    for j, b in enumerate(basliklar, start=1):
        h = ws.cell(row=1, column=j)
        h.font = Font(bold=True, color="000000" if df.columns[j - 1] in sari_sutunlar else "FFFFFF")
        h.fill = sari if df.columns[j - 1] in sari_sutunlar else koyu
        h.alignment = Alignment(vertical="center", wrap_text=True)
        ornek = [len(str(ws.cell(row=i, column=j).value or "")) for i in range(2, min(ws.max_row, 300) + 1)]
        uzunluk = max([len(b) + 2] + ornek)
        ws.column_dimensions[get_column_letter(j)].width = min(max(uzunluk + 2, 8), 60 if j in uzun else 40)
        if j in uzun:
            for i in range(2, ws.max_row + 1):
                ws.cell(row=i, column=j).alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    if ws.max_row >= 2 and basliklar:
        ref = f"A1:{get_column_letter(len(basliklar))}{ws.max_row}"
        t = Table(displayName=tablo_adi, ref=ref)
        t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        ws.add_table(t)
    if yazdir_yatay:
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_title_rows = "1:1"


def _guvenli_sayfa_adi(ad, kullanilan):
    s = re.sub(r"[\[\]\*\?/\\:]", "_", str(ad))[:31] or "Sayfa"
    if s == BILGI_SAYFASI:
        s = s + " (veri)"
    t, i = s, 2
    while t in kullanilan:
        t = f"{s[:28]}_{i}"
        i += 1
    kullanilan.add(t)
    return t


def excel_yaz(yol: Path, sayfalar: dict[str, pd.DataFrame], sari: dict[str, set] | None = None,
              bilgi: list[tuple] | None = None) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    yol = Path(yol).with_suffix(".xlsx")
    wb = Workbook()
    wb.remove(wb.active)
    kullanilan = set()
    for i, (ad, df) in enumerate(sayfalar.items(), start=1):
        ws = wb.create_sheet(_guvenli_sayfa_adi(ad, kullanilan))
        _sayfa_yaz(ws, df, f"Tablo{i}", (sari or {}).get(ad, set()))
    if bilgi:
        ws = wb.create_sheet(BILGI_SAYFASI)
        for satir in bilgi:
            ws.append([_hucre_degeri(v) for v in satir])
            r = ws.max_row
            if len(satir) == 1 and satir[0]:
                ws.cell(row=r, column=1).font = Font(bold=True, size=12)
            for c in ws[r]:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions["A"].width = 30
        ws.column_dimensions["B"].width = 34
        ws.column_dimensions["C"].width = 60
    yol.parent.mkdir(parents=True, exist_ok=True)
    wb.save(yol)
    return yol


# --------------------------------------------------------------------------- #
#  Anahtar
# --------------------------------------------------------------------------- #

def anahtar_yukle(yol: Path) -> tuple[bytes, bool]:
    yol = Path(yol)
    if yol.exists():
        return bytes.fromhex(yol.read_text().strip()), False
    yol.parent.mkdir(parents=True, exist_ok=True)
    k = secrets.token_bytes(32)
    yol.write_text(k.hex())
    try:
        os.chmod(yol, 0o600)
    except OSError:
        pass
    return k, True


# --------------------------------------------------------------------------- #
#  Ana işlem
# --------------------------------------------------------------------------- #

KVKK_UYARILARI = [
    "Psödonim liste hâlâ kişisel veridir (KVKK m.3). Yalnızca yetkili kişilerle, amacıyla sınırlı paylaşın.",
    "Gizli anahtar ve eşleştirme tablosu bu listeyle birlikte paylaşılmaz; ayrı ve erişimi kısıtlı yerde saklanır.",
    "Geri dönüş gerekmiyorsa anahtar ve eşleştirme tablosu imha edilmelidir.",
    "Sarı başlıklı sütunlar dolaylı tanımlayıcıdır; birleşimleri kişiyi tanıtabilir.",
    "'*' bastırılmış (gizlenmiş) değerdir. [İSİM] notlardan çıkarılmış bir isimdir.",
]


def isle(girdi: Path, sayfalar: dict[str, pd.DataFrame], planlar: dict[str, list[dict]],
         anahtar_yolu: Path | None = None, geri_donussuz: bool = False, cikti: Path | None = None,
         bastir_ac: bool = False, k: int = VARSAYILAN_K) -> dict:
    """Planı uygular; liste, rapor ve eşleştirme dosyalarını yazar, yollarını döndürür."""
    girdi = Path(girdi)
    if geri_donussuz:
        anahtar, yeni = secrets.token_bytes(32), False
    else:
        anahtar, yeni = anahtar_yukle(Path(anahtar_yolu or VARSAYILAN_ANAHTAR))
    ps = Psodonimlestirici(anahtar, eslestirme_tut=not geri_donussuz)

    kayit, risk_ozet, riskli_gruplar = [], [], []
    cikti_sayfalar, sari = {}, {}
    toplam_bastirilan = 0
    for ad, df in sayfalar.items():
        plan = planlar[ad]
        isimler = []
        for p in plan:
            if p["kategori"] == KAT_AD and p["islem"] != "koru":
                isimler += list(df[p["sutun"]])
        ps.isimleri_tanit(isimler)

        out = df.copy().astype(object)
        for p in plan:
            col = p["sutun"]
            if p["islem"] not in ("sil", "koru"):
                out[col] = ps.uygula(df[col], p["islem"], p["onek"], p["kategori"], str(col))
            dolu = int(df[col].map(lambda v: not is_blank(v)).sum())
            kayit.append({"Sayfa": ad, "Sütun": col, "Tespit": p["kategori"],
                          "İşlem": ISLEM_ACIKLAMA.get(p["islem"], p["islem"]), "Kod": p["islem"],
                          "Dolu hücre": dolu, "Karar": p["kaynak"], "Not": p.get("not", "")})

        qi_cols = [p["sutun"] for p in plan if dolayli_mi(p)]
        qi = out[qi_cols] if qi_cols else pd.DataFrame(index=out.index)
        once = risk_analizi(qi, k)
        bastirilan, sonra = 0, once
        if bastir_ac and once["riskli_sayi"]:
            qi2, bastirilan = bastir(qi, k)
            for c in qi_cols:
                out[c] = qi2[c]
            sonra = risk_analizi(qi2, k)
            toplam_bastirilan += bastirilan
        benzersiz = [str(p["sutun"]) for p in plan if p["islem"] == "koru" and p["kategori"] == "—"
                     and len(df) >= VARSAYILAN_K and df[p["sutun"]].nunique(dropna=True) == len(df)]
        risk_ozet.append({
            "Sayfa": ad, "Satır": len(df),
            "Dolaylı tanımlayıcılar": ", ".join(map(str, qi_cols)) or "—",
            "k (eşik)": k, "En küçük grup": once["en_kucuk"],
            f"k<{k} kayıt": once["riskli_sayi"],
            "Bastırılan hücre": bastirilan,
            "Bastırma sonrası en küçük grup": sonra["en_kucuk"],
            "Bastırma sonrası riskli kayıt": sonra["riskli_sayi"],
            "Her satırda farklı değerli sütunlar (kimlik olabilir)": ", ".join(benzersiz) or "—",
        })
        for g, c in once["gruplar"][:500]:
            riskli_gruplar.append({"Sayfa": ad, "Kombinasyon": g, "Kişi sayısı": c})

        out = out.drop(columns=[p["sutun"] for p in plan if p["islem"] == "sil"])
        out = _sayiya_cevir(out, [p["sutun"] for p in plan if p["islem"] == "koru"])
        cikti_sayfalar[ad] = out
        sari[ad] = set(qi_cols)

    zaman_dt = datetime.now()
    zaman = zaman_dt.strftime("%Y%m%d_%H%M%S")
    cikti = Path(cikti) if cikti else girdi.with_name(f"{girdi.stem}_psodonim.xlsx")

    bilgi = [("KVKK Psödonimleştirme Bilgisi",), (),
             ("İşlem tarihi", zaman_dt.strftime("%d.%m.%Y %H:%M")),
             ("Araç", f"KVKK Psödonimleştirme Aracı {SURUM} (yerel çalışır)"),
             ("Yöntem", "Gizli anahtarlı HMAC-SHA256 takma kimlik; genelleştirme; bastırma"),
             ("Mod", "Geri dönüşü olmayan (tek seferlik anahtar, eşleştirme tablosu yok)" if geri_donussuz
              else "Geri döndürülebilir (anahtar ve eşleştirme tablosu veri sorumlusunda)"),
             ("k-anonimlik eşiği", k),
             ("Bastırma", f"Açık — {toplam_bastirilan} hücre '*' ile gizlendi" if bastir_ac else "Kapalı"),
             (), ("Sütunlara uygulanan işlemler",), ("Sayfa", "Sütun", "İşlem")]
    for r in kayit:
        bilgi.append((r["Sayfa"], r["Sütun"], r["İşlem"]))
    bilgi += [(), ("Uyarılar",)] + [("•", u) for u in KVKK_UYARILARI]
    cikti = excel_yaz(cikti, cikti_sayfalar, sari, bilgi)

    rapor = girdi.with_name(f"{girdi.stem}_RAPOR_{zaman}.xlsx")
    excel_yaz(rapor, {"İşlem Kaydı": pd.DataFrame(kayit),
                      "Risk Özeti": pd.DataFrame(risk_ozet).set_index("Sayfa").T.reset_index()
                      .rename(columns={"index": "Ölçüt"}),
                      "Riskli Gruplar": pd.DataFrame(riskli_gruplar or
                                                     [{"Sayfa": "—", "Kombinasyon": "Riskli grup yok",
                                                       "Kişi sayısı": None}])})

    es_yol = None
    if ps.eslestirme_tut and ps.eslestirme:
        es_yol = girdi.with_name(f"{girdi.stem}_ESLESTIRME_GIZLI_{zaman}.xlsx")
        excel_yaz(es_yol, {"Eşleştirme": pd.DataFrame(
            [{"takma_kimlik": t, "orijinal_deger": o, "kategori": kat}
             for t, (o, kat) in ps.eslestirme.items()])})
        try:
            os.chmod(es_yol, 0o600)
        except OSError:
            pass

    return {"cikti": cikti, "rapor": rapor, "eslestirme": es_yol,
            "anahtar": None if geri_donussuz else Path(anahtar_yolu or VARSAYILAN_ANAHTAR).resolve(),
            "yeni_anahtar": yeni, "geri_donussuz": geri_donussuz,
            "satir": sum(len(d) for d in sayfalar.values()),
            "bastirilan": toplam_bastirilan, "isim_etiketi": ps.isim_sayaci,
            "risk": risk_ozet,
            "korunan": [str(p["sutun"]) for pl in planlar.values() for p in pl if p["islem"] == "koru"]}


def eslestirme_oku(yol: Path) -> dict[str, str]:
    yol = Path(yol)
    if yol.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        es = pd.read_excel(yol, dtype=str)
    else:
        es = pd.read_csv(yol, dtype=str, encoding="utf-8-sig")
    if "takma_kimlik" not in es.columns or "orijinal_deger" not in es.columns:
        raise ValueError("Bu dosya bir eşleştirme tablosu değil (takma_kimlik / orijinal_deger sütunları yok).")
    return dict(zip(es["takma_kimlik"], es["orijinal_deger"]))


def geri_al(girdi: Path, eslestirme_yolu: Path, cikti: Path | None = None) -> Path:
    girdi = Path(girdi)
    tablo = eslestirme_oku(eslestirme_yolu)
    sayfalar = oku(girdi)
    bulunan = 0

    def cevir(v):
        if not isinstance(v, str):
            return v

        def r(m):
            nonlocal bulunan
            if m.group(0) in tablo:
                bulunan += 1
                return tablo[m.group(0)]
            return m.group(0)
        return RE_TOKEN.sub(r, v)

    for ad, df in sayfalar.items():
        sayfalar[ad] = df.map(cevir)
    if bulunan == 0:
        raise ValueError("Listede bu eşleştirme tablosuna ait takma kimlik bulunamadı. "
                         "Doğru eşleştirme tablosunu seçtiğinizden emin olun.")
    stem = girdi.stem.replace("_psodonim", "")
    cikti = Path(cikti) if cikti else girdi.with_name(f"{stem}_geri_alindi.xlsx")
    return excel_yaz(cikti, sayfalar)


# --------------------------------------------------------------------------- #
#  Komut satırı
# --------------------------------------------------------------------------- #

def plan_yazdir(sayfa, plan, df, k):
    print(f"\n  Sayfa: {sayfa}")
    print(f"  {'Sütun':<26} {'Tespit':<26} {'İşlem':<7} Not")
    print("  " + "-" * 86)
    for p in plan:
        isaret = "  " if p["islem"] == "koru" else "▶ "
        print(f"{isaret}{str(p['sutun'])[:26]:<26} {p['kategori'][:26]:<26} {p['islem']:<7} {p['not']}")
    r = risk_analizi(qi_tablosu(df, plan), k)
    print("\n  " + risk_metni(r, k))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    ap = argparse.ArgumentParser(
        description="KVKK uyumlu psödonimleştirme aracı (tamamen yerel çalışır).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Kullanım" + __doc__.split("Kullanım", 1)[1])
    ap.add_argument("girdi", nargs="?", help="XLSX / XLS / CSV / TSV / JSON dosyası")
    ap.add_argument("-o", "--cikti", help="Çıktı dosyası (varsayılan: <ad>_psodonim.xlsx)")
    ap.add_argument("-k", "--anahtar", default=str(VARSAYILAN_ANAHTAR),
                    help="Gizli anahtar dosyası (yoksa oluşturulur). Aynı anahtar = aynı takma kimlikler.")
    ap.add_argument("--sutun", action="append", default=[], metavar="AD=ISLEM",
                    help="Sütun işlemini elle belirle. İşlemler: " + ", ".join(ISLEMLER))
    ap.add_argument("--onizle", action="store_true", help="Yalnızca planı ve riski göster, dosya yazma")
    ap.add_argument("--geri-donussuz", "--eslestirme-yok", dest="geri_donussuz", action="store_true",
                    help="Tek seferlik anahtar kullan; anahtar ve eşleştirme tablosu kaydedilmez")
    ap.add_argument("--bastir", action="store_true",
                    help="k-anonimliği sağlamak için riskli kayıtlarda dolaylı tanımlayıcıları '*' ile gizle")
    ap.add_argument("--k", type=int, default=VARSAYILAN_K, help="k-anonimlik eşiği (varsayılan 5)")
    ap.add_argument("--geri-al", metavar="ESLESTIRME.xlsx",
                    help="Psödonim listeyi eşleştirme tablosuyla orijinaline döndür (yetkili kullanım)")
    ap.add_argument("-y", "--evet", action="store_true", help="Onay sormadan çalış")
    a = ap.parse_args(argv)

    if not a.girdi:
        a.girdi = input("İşlenecek dosyanın yolu: ").strip().strip('"').strip("'")
    girdi = Path(a.girdi)
    if not girdi.exists():
        sys.exit(f"Dosya bulunamadı: {girdi}")

    if a.geri_al:
        yol = geri_al(girdi, Path(a.geri_al), Path(a.cikti) if a.cikti else None)
        print(f"✔ Geri alınmış dosya: {yol}")
        print("  Not: '*' ile bastırılan, aralığa indirilen ve [İSİM] olan değerler geri gelmez.")
        print("  Bu dosya gerçek kişisel veri içerir; işiniz bitince silin.")
        return

    elle = {}
    for s in a.sutun:
        if "=" not in s:
            sys.exit(f"Hatalı --sutun biçimi: {s}  (doğrusu: \"Sütun Adı=islem\")")
        kk, v = s.rsplit("=", 1)
        if v.strip() not in ISLEMLER:
            sys.exit(f"Bilinmeyen işlem '{v}'. Geçerli: {', '.join(ISLEMLER)}")
        elle[kk.strip()] = v.strip()

    sayfalar = oku(girdi)
    planlar = {ad: plan_olustur(df, elle) for ad, df in sayfalar.items()}

    print("\n=== KVKK Psödonimleştirme Planı ===")
    print(f"Dosya: {girdi.name}  |  Sayfa: {len(sayfalar)}  |  "
          f"Satır: {sum(len(d) for d in sayfalar.values())}")
    for ad, plan in planlar.items():
        plan_yazdir(ad, plan, sayfalar[ad], a.k)
    print("\n  Yanlış tespit için: --sutun \"Sütun Adı=islem\"   (işlemler: " + ", ".join(ISLEMLER) + ")")

    if a.onizle:
        return
    if not a.evet and sys.stdin.isatty():
        if input("\nBu planla devam edilsin mi? [E/h]: ").strip().lower() in ("h", "hayir", "hayır", "n", "no"):
            print("İptal edildi.")
            return

    s = isle(girdi, sayfalar, planlar, Path(a.anahtar), geri_donussuz=a.geri_donussuz,
             cikti=Path(a.cikti) if a.cikti else None, bastir_ac=a.bastir, k=a.k)
    print(f"\n✔ Psödonim liste (paylaşılabilir) : {s['cikti']}")
    print(f"✔ Rapor (PAYLAŞMAYIN)             : {s['rapor']}")
    if s["eslestirme"]:
        print(f"⚠ Eşleştirme tablosu (GİZLİ)      : {s['eslestirme']}")
    if s["geri_donussuz"]:
        print("• Geri dönüşü olmayan mod: anahtar kaydedilmedi, eşleştirme tablosu üretilmedi.")
    else:
        print(f"{'⚠ YENİ anahtar oluşturuldu' if s['yeni_anahtar'] else '• Kullanılan anahtar'}       : {s['anahtar']}")
    if a.bastir:
        print(f"• Bastırma: {s['bastirilan']} hücre '*' ile gizlendi.")
    print("\nKVKK hatırlatmaları:")
    for u in KVKK_UYARILARI[:3]:
        print("  • " + u)


if __name__ == "__main__":
    main()
