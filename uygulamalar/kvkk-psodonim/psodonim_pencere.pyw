#!/usr/bin/env python3
"""KVKK Psödonimleştirme Aracı — pencere arayüzü.
Maskeleme işini psodonimlestir.py yapar; bu dosya yalnızca pencereyi açar."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
import psodonimlestir as P  # noqa: E402

ISLEM_ADLARI = {
    "token": "Takma kimlik",
    "maske": "Kısmi maske",
    "yil": "Yıla indir",
    "yil5": "5 yıllık aralık",
    "aralik": "Aralığa indir",
    "posta": "Posta kodu (2 hane)",
    "metin": "Metin içi tarama",
    "sil": "Sütunu sil",
    "koru": "Dokunma",
}
AD_TO_ISLEM = {v: k for k, v in ISLEM_ADLARI.items()}
GIRDI_TURLERI = [("Desteklenen listeler", "*.xlsx *.xls *.xlsm *.csv *.tsv *.json"),
                 ("Excel", "*.xlsx *.xls *.xlsm"), ("CSV / TSV", "*.csv *.tsv"),
                 ("JSON", "*.json"), ("Tüm dosyalar", "*.*")]
EXCEL_TURU = [("Excel", "*.xlsx")]
ESLESTIRME_TURLERI = [("Eşleştirme tablosu", "*.xlsx *.csv"), ("Tüm dosyalar", "*.*")]


def klasor_ac(yol: Path):
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(yol))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(yol)])
        else:
            subprocess.Popen(["xdg-open", str(yol)])
    except Exception:
        pass


class Uygulama(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"KVKK Psödonimleştirme Aracı {P.SURUM}")
        self.geometry("1120x760")
        self.minsize(900, 600)

        self.girdi: Path | None = None
        self.sayfalar: dict = {}
        self.planlar: dict = {}
        self.son_klasor: Path | None = None
        self._editor = None
        self._iid: dict = {}

        self.v_dosya = tk.StringVar(value="Henüz dosya seçilmedi")
        self.v_anahtar = tk.StringVar(value=str(P.VARSAYILAN_ANAHTAR))
        self.v_geri_donussuz = tk.BooleanVar(value=False)
        self.v_bastir = tk.BooleanVar(value=False)
        self.v_k = tk.IntVar(value=P.VARSAYILAN_K)
        self.v_risk = tk.StringVar(value="")
        self.v_durum = tk.StringVar(value="Başlamak için bir liste seçin.")

        self._stil()
        self._arayuz()

    # ------------------------------------------------------------------ #
    def _stil(self):
        s = ttk.Style(self)
        if "clam" in s.theme_names() and not sys.platform.startswith("win"):
            s.theme_use("clam")
        s.configure("Baslik.TLabel", font=("Segoe UI", 15, "bold"))
        s.configure("Alt.TLabel", foreground="#555")
        s.configure("RiskVar.TLabel", foreground="#9a5b00", font=("Segoe UI", 9, "bold"))
        s.configure("RiskYok.TLabel", foreground="#1e7b34", font=("Segoe UI", 9, "bold"))
        s.configure("Ana.TButton", font=("Segoe UI", 10, "bold"), padding=(14, 6))
        s.configure("Treeview", rowheight=24)
        s.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

    def _arayuz(self):
        dis = ttk.Frame(self, padding=12)
        dis.pack(fill="both", expand=True)

        ttk.Label(dis, text="KVKK Psödonimleştirme Aracı", style="Baslik.TLabel").pack(anchor="w")
        ttk.Label(dis, style="Alt.TLabel",
                  text="Listedeki kişisel verileri tespit eder ve takma kimliklerle değiştirir. "
                       "Tüm işlem bu bilgisayarda yapılır; veri dışarı gönderilmez.").pack(anchor="w", pady=(0, 10))

        # Alt bölümler önce alta yerleşir; tablo kalan alanı kullanır (küçük ekranda düğmeler kaybolmaz).
        ttk.Label(dis, textvariable=self.v_durum, style="Alt.TLabel").pack(side="bottom", anchor="w", pady=(6, 0))
        f4 = ttk.Frame(dis, padding=(0, 10, 0, 0))
        f4.pack(side="bottom", fill="x")
        f3 = ttk.LabelFrame(dis, text=" 3. Ayarlar ", padding=8)
        f3.pack(side="bottom", fill="x")

        # 1. Dosya
        f1 = ttk.LabelFrame(dis, text=" 1. Liste ", padding=8)
        f1.pack(fill="x")
        ttk.Button(f1, text="📂  Liste Seç…", command=self.dosya_sec).pack(side="left")
        ttk.Label(f1, textvariable=self.v_dosya).pack(side="left", padx=10)

        # 2. Plan tablosu
        f2 = ttk.LabelFrame(dis, text=" 2. Tespit edilen sütunlar — işlemi değiştirmek için satıra çift tıklayın ",
                            padding=8)
        f2.pack(fill="both", expand=True, pady=8)
        ust = ttk.Frame(f2)
        ust.pack(fill="both", expand=True)

        kolonlar = ("sayfa", "sutun", "tespit", "islem", "ornek", "sonuc")
        self.tablo = ttk.Treeview(ust, columns=kolonlar, show="headings", selectmode="extended",
                                  height=8)
        for k, baslik, gen in [("sayfa", "Sayfa", 70), ("sutun", "Sütun", 130),
                               ("tespit", "Tespit", 150), ("islem", "İşlem", 125),
                               ("ornek", "Örnek değer", 160), ("sonuc", "Sonuç önizleme", 160)]:
            self.tablo.heading(k, text=baslik)
            self.tablo.column(k, width=gen, anchor="w", stretch=k in ("ornek", "sonuc"))
        self.tablo.tag_configure("islenecek", background="#eef6ee")
        self.tablo.tag_configure("dolayli", background="#fff2c2")
        self.tablo.tag_configure("silinecek", background="#fbeaea")
        self.tablo.tag_configure("ozel", background="#fbeaea", foreground="#a00")
        sb = ttk.Scrollbar(ust, orient="vertical", command=self.tablo.yview)
        self.tablo.configure(yscrollcommand=sb.set)
        self.tablo.bind("<Double-1>", self._hucre_duzenle)
        self.tablo.bind("<Button-1>", self._editor_kapat, add="+")
        for olay in ("<MouseWheel>", "<Button-4>", "<Button-5>", "<Configure>"):
            self.tablo.bind(olay, self._editor_kapat, add="+")

        yan = ttk.Frame(ust, padding=(10, 0, 0, 0))
        yan.pack(side="right", fill="y")
        sb.pack(side="right", fill="y")
        self.tablo.pack(side="left", fill="both", expand=True)
        ttk.Label(yan, text="Seçili satırlara:").pack(anchor="w")
        self.cb_toplu = ttk.Combobox(yan, values=list(ISLEM_ADLARI.values()), state="readonly", width=20)
        self.cb_toplu.set(ISLEM_ADLARI["token"])
        self.cb_toplu.pack(anchor="w", pady=4)
        ttk.Button(yan, text="Uygula", command=self._toplu_uygula).pack(anchor="w", fill="x")
        ttk.Separator(yan).pack(fill="x", pady=10)
        lejant = ("Takma kimlik: KISI-6BBD…\nAynı kişi = aynı kimlik\n\n"
                  "5 yıllık aralık:\n12.03.1987 → 1985-1989\n"
                  "Aralığa indir: 39 → 35-39\n"
                  "Metin içi tarama: nottaki\ntelefon, e-posta, TCKN,\nIBAN ve isimler\n\n"
                  "Sarı: dolaylı tanımlayıcı\n(birleşimi kişiyi tanıtabilir)\n"
                  "Kırmızı: KVKK m.6 özel\nnitelikli veri (silinir)")
        ttk.Label(yan, text=lejant, style="Alt.TLabel", justify="left").pack(anchor="w")

        self.lbl_risk = ttk.Label(f2, textvariable=self.v_risk, wraplength=1000, justify="left")
        self.lbl_risk.pack(side="bottom", fill="x", pady=(8, 0), before=ust)

        # 3. Ayarlar
        ttk.Label(f3, text="Gizli anahtar dosyası:").grid(row=0, column=0, sticky="w")
        self.e_anahtar = ttk.Entry(f3, textvariable=self.v_anahtar)
        self.e_anahtar.grid(row=0, column=1, sticky="ew", padx=6)
        self.b_anahtar = ttk.Button(f3, text="Gözat…", command=self._anahtar_sec)
        self.b_anahtar.grid(row=0, column=2)
        ttk.Label(f3, style="Alt.TLabel",
                  text="Aynı anahtarla işlenen listelerde aynı kişi aynı takma kimliği alır. "
                       "Anahtarı listeyle birlikte PAYLAŞMAYIN."
                  ).grid(row=1, column=0, columnspan=3, sticky="w")
        ttk.Checkbutton(f3, variable=self.v_geri_donussuz, command=self._mod_degisti,
                        text="Geri dönüşü olmayan çıktı (tek seferlik anahtar; anahtar ve eşleştirme "
                             "tablosu kaydedilmez)").grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        satir = ttk.Frame(f3)
        satir.grid(row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Checkbutton(satir, variable=self.v_bastir, command=self._risk_guncelle,
                        text="Bastır: riskli kayıtlarda dolaylı tanımlayıcıları '*' ile gizle   — eşik k ="
                        ).pack(side="left")
        ttk.Spinbox(satir, from_=2, to=50, width=4, textvariable=self.v_k,
                    command=self._risk_guncelle).pack(side="left", padx=4)
        f3.columnconfigure(1, weight=1)

        # 4. Düğmeler
        self.btn_calis = ttk.Button(f4, text="🔒  Psödonimleştir", style="Ana.TButton",
                                    command=self.calistir, state="disabled")
        self.btn_calis.pack(side="left")
        ttk.Button(f4, text="↩  Geri Al…", command=self.geri_al).pack(side="left", padx=8)
        self.btn_klasor = ttk.Button(f4, text="📁  Çıktı Klasörünü Aç", state="disabled",
                                     command=lambda: self.son_klasor and klasor_ac(self.son_klasor))
        self.btn_klasor.pack(side="left")
        self.ilerleme = ttk.Progressbar(f4, mode="indeterminate", length=140)
        self.ilerleme.pack(side="right")

    # ------------------------------------------------------------------ #
    #  Dosya yükleme ve plan
    # ------------------------------------------------------------------ #
    def dosya_sec(self):
        yol = filedialog.askopenfilename(title="Psödonimleştirilecek listeyi seçin", filetypes=GIRDI_TURLERI)
        if yol:
            self.dosya_yukle(Path(yol))

    def dosya_yukle(self, yol: Path):
        try:
            self.config(cursor="watch")
            self.update()
            sayfalar = P.oku(yol)
            planlar = {ad: P.plan_olustur(df) for ad, df in sayfalar.items()}
        except Exception as e:
            messagebox.showerror("Dosya okunamadı", f"{yol.name} okunamadı:\n\n{e}")
            return
        finally:
            self.config(cursor="")
        self.girdi, self.sayfalar, self.planlar = yol, sayfalar, planlar
        satir = sum(len(d) for d in self.sayfalar.values())
        self.v_dosya.set(f"{yol.name}   ({len(self.sayfalar)} sayfa, {satir} satır)")
        # Önizleme için mevcut anahtar varsa onu kullan (yeni anahtar dosyası oluşturmadan)
        ak = Path(self.v_anahtar.get())
        try:
            k = bytes.fromhex(ak.read_text().strip()) if ak.exists() else os.urandom(32)
        except Exception:
            k = os.urandom(32)
        self._onizleyici = P.Psodonimlestirici(k, eslestirme_tut=False)
        self._tablo_doldur()
        self._risk_guncelle()
        self.btn_calis.config(state="normal")
        islenen = sum(1 for pl in self.planlar.values() for p in pl if p["islem"] != "koru")
        self.v_durum.set(f"{islenen} sütunda kişisel veri tespit edildi. Planı kontrol edip "
                         "'Psödonimleştir'e basın.")

    def _ornek(self, sayfa, sutun):
        for v in self.sayfalar[sayfa][sutun]:
            if not P.is_blank(v):
                return v
        return ""

    def _satir_degerleri(self, sayfa, p):
        ornek = self._ornek(sayfa, p["sutun"])
        if p["islem"] == "sil":
            sonuc = "(sütun kaldırılacak)"
        elif p["islem"] == "koru" or P.is_blank(ornek):
            sonuc = ornek
        else:
            try:
                s = P.pd.Series([ornek], dtype=object)
                sonuc = self._onizleyici.uygula(s, p["islem"], p["onek"], p["kategori"], str(p["sutun"]))[0]
            except Exception:
                sonuc = "?"

        def kisalt(x):
            if isinstance(x, (P.datetime, P.date)) and not getattr(x, "hour", 0) and not getattr(x, "minute", 0):
                x = x.strftime("%d.%m.%Y")
            x = "" if P.is_blank(x) else str(x)
            return x[:60] + "…" if len(x) > 60 else x
        return (sayfa, p["sutun"], p["kategori"], ISLEM_ADLARI.get(p["islem"], p["islem"]),
                kisalt(ornek), kisalt(sonuc))

    @staticmethod
    def _etiket(p):
        if p["kategori"] == P.KAT_OZEL:
            return ("ozel",)
        if p["islem"] == "sil":
            return ("silinecek",)
        if P.dolayli_mi(p):
            return ("dolayli",)
        return ("islenecek",) if p["islem"] != "koru" else ()

    def _tablo_doldur(self):
        self._editor_kapat()
        self.tablo.delete(*self.tablo.get_children())
        self._iid = {}
        for sayfa, plan in self.planlar.items():
            for i, p in enumerate(plan):
                iid = self.tablo.insert("", "end", values=self._satir_degerleri(sayfa, p), tags=self._etiket(p))
                self._iid[iid] = (sayfa, i)

    def _islem_ata(self, iid, islem):
        sayfa, i = self._iid[iid]
        p = self.planlar[sayfa][i]
        p["islem"], p["kaynak"] = islem, "elle"
        if islem == "token" and not p["onek"]:
            p["onek"] = P.onek_uret(p["sutun"])
        self.tablo.item(iid, values=self._satir_degerleri(sayfa, p), tags=self._etiket(p))

    def _editor_kapat(self, _=None):
        ed = self._editor
        if ed is not None and ed.winfo_exists():
            ed.destroy()
        self._editor = None

    def _hucre_duzenle(self, olay):
        self._editor_kapat()
        iid = self.tablo.identify_row(olay.y)
        if not iid or not self.tablo.bbox(iid, "islem"):
            return
        x, y, w, h = self.tablo.bbox(iid, "islem")
        sayfa, i = self._iid[iid]
        cb = ttk.Combobox(self.tablo, values=list(ISLEM_ADLARI.values()), state="readonly")
        cb.set(ISLEM_ADLARI[self.planlar[sayfa][i]["islem"]])
        cb.place(x=x, y=y, width=max(w, 150), height=h)
        cb.focus_set()
        self._editor = cb

        def bitir(_=None):
            self._islem_ata(iid, AD_TO_ISLEM[cb.get()])
            self._editor_kapat()
            self._risk_guncelle()
        cb.bind("<<ComboboxSelected>>", bitir)
        cb.bind("<Escape>", self._editor_kapat)

    def _toplu_uygula(self):
        secili = self.tablo.selection()
        if not secili:
            messagebox.showinfo("Seçim yok", "Önce tablodan bir veya daha fazla satır seçin "
                                "(Ctrl/Shift ile çoklu seçim).")
            return
        for iid in secili:
            self._islem_ata(iid, AD_TO_ISLEM[self.cb_toplu.get()])
        self._risk_guncelle()

    def _k(self) -> int:
        try:
            return max(2, int(self.v_k.get()))
        except (tk.TclError, ValueError):
            return P.VARSAYILAN_K

    def _risk_guncelle(self, _=None):
        if not self.sayfalar:
            return
        k = self._k()
        parcalar, riskli = [], False
        for ad, df in self.sayfalar.items():
            r = P.risk_analizi(P.qi_tablosu(df, self.planlar[ad]), k)
            on = f"[{ad}] " if len(self.sayfalar) > 1 else ""
            parcalar.append(on + P.risk_metni(r, k))
            riskli = riskli or r["riskli_sayi"] > 0
        if riskli and self.v_bastir.get():
            parcalar.append("'Bastır' açık: riskli kayıtlarda dolaylı tanımlayıcılar '*' ile gizlenecek.")
        self.v_risk.set("\n".join(parcalar))
        self.lbl_risk.configure(style="RiskVar.TLabel" if riskli else "RiskYok.TLabel")

    def _mod_degisti(self):
        durum = "disabled" if self.v_geri_donussuz.get() else "normal"
        self.e_anahtar.config(state=durum)
        self.b_anahtar.config(state=durum)

    def _anahtar_sec(self):
        yol = filedialog.asksaveasfilename(title="Anahtar dosyası (varsa seçin, yoksa yeni ad verin)",
                                           defaultextension=".key", confirmoverwrite=False,
                                           initialfile=Path(self.v_anahtar.get()).name,
                                           filetypes=[("Anahtar", "*.key"), ("Tüm dosyalar", "*.*")])
        if yol:
            self.v_anahtar.set(yol)

    # ------------------------------------------------------------------ #
    #  Çalıştırma
    # ------------------------------------------------------------------ #
    def _mesgul(self, evet: bool, mesaj: str = ""):
        if evet:
            self.btn_calis.config(state="disabled")
            self.ilerleme.start(12)
            self.config(cursor="watch")
        else:
            self.btn_calis.config(state="normal" if self.girdi else "disabled")
            self.ilerleme.stop()
            self.config(cursor="")
        if mesaj:
            self.v_durum.set(mesaj)

    def calistir(self):
        if not self.girdi:
            return
        self._editor_kapat()
        if self.v_geri_donussuz.get() and not messagebox.askyesno(
                "Geri dönüşü olmayan işlem",
                "Tek seferlik bir anahtar kullanılacak; anahtar ve eşleştirme tablosu kaydedilmeyecek. "
                "Takma kimliklerden orijinal verilere kimse dönemeyecek.\n\nDevam edilsin mi?"):
            return
        varsayilan = self.girdi.with_name(f"{self.girdi.stem}_psodonim.xlsx")
        cikti = filedialog.asksaveasfilename(
            title="Psödonim listeyi kaydet", initialdir=str(varsayilan.parent),
            initialfile=varsayilan.name, defaultextension=".xlsx", filetypes=EXCEL_TURU)
        if not cikti:
            return
        self._mesgul(True, "İşleniyor…")
        args = dict(girdi=self.girdi, sayfalar=self.sayfalar, planlar=self.planlar,
                    anahtar_yolu=Path(self.v_anahtar.get()), geri_donussuz=self.v_geri_donussuz.get(),
                    cikti=Path(cikti), bastir_ac=self.v_bastir.get(), k=self._k())

        def is_parcacigi():
            try:
                sonuc = P.isle(**args)
                self.after(0, lambda: self._bitti(sonuc))
            except Exception as e:
                ayrinti = traceback.format_exc()
                self.after(0, lambda hata=e: self._hata(hata, ayrinti))
        threading.Thread(target=is_parcacigi, daemon=True).start()

    def _hata(self, e, ayrinti):
        self._mesgul(False, "Hata oluştu.")
        messagebox.showerror("Hata", f"İşlem tamamlanamadı:\n\n{e}\n\n{ayrinti[-800:]}")

    def _bitti(self, s):
        self.son_klasor = Path(s["cikti"]).parent
        self.btn_klasor.config(state="normal")
        ozet = f"Tamamlandı: {s['satir']} satır işlendi → {Path(s['cikti']).name}"
        if s["bastirilan"]:
            ozet += f"  |  {s['bastirilan']} hücre bastırıldı"
        self._mesgul(False, ozet)
        satirlar = [f"✔ Psödonim liste (paylaşılabilir):\n   {s['cikti']}",
                    f"✔ Rapor: işlem kaydı ve risk analizi (PAYLAŞMAYIN):\n   {s['rapor']}"]
        if s["eslestirme"]:
            satirlar.append(f"⚠ Eşleştirme tablosu (GİZLİ):\n   {s['eslestirme']}")
        if s["geri_donussuz"]:
            satirlar.append("• Geri dönüşü olmayan mod: anahtar ve eşleştirme tablosu kaydedilmedi.")
        else:
            satirlar.append(f"{'⚠ Yeni anahtar oluşturuldu' if s['yeni_anahtar'] else '• Kullanılan anahtar'}:\n"
                            f"   {s['anahtar']}")
        if s["bastirilan"]:
            satirlar.append(f"• k-anonimlik: {s['bastirilan']} hücre '*' ile bastırıldı.")
        satirlar.append("\nKVKK hatırlatmaları:\n"
                        "• Psödonim liste hâlâ kişisel veridir; yalnızca yetkililerle paylaşın.\n"
                        "• Anahtarı ve eşleştirme tablosunu listeden AYRI, kilitli bir yerde saklayın.\n"
                        "• Geri dönüş gerekmiyorsa ikisini de imha edin.")
        if s["korunan"]:
            liste = ", ".join(s["korunan"][:8]) + (" …" if len(s["korunan"]) > 8 else "")
            satirlar.append(f"• Dokunulmayan sütunlar: {liste}")
        messagebox.showinfo("Psödonimleştirme tamamlandı", "\n".join(satirlar))

    def geri_al(self):
        psd = filedialog.askopenfilename(title="1/2 — Psödonim listeyi seçin", filetypes=GIRDI_TURLERI)
        if not psd:
            return
        es = filedialog.askopenfilename(title="2/2 — Eşleştirme tablosunu seçin (…_ESLESTIRME_GIZLI_….xlsx)",
                                        initialdir=str(Path(psd).parent), filetypes=ESLESTIRME_TURLERI)
        if not es:
            return
        try:
            self._mesgul(True, "Geri alınıyor…")
            self.update()
            yol = P.geri_al(Path(psd), Path(es))
        except Exception as e:
            self._mesgul(False, "Hata oluştu.")
            messagebox.showerror("Geri alınamadı", str(e))
            return
        self.son_klasor = Path(yol).parent
        self.btn_klasor.config(state="normal")
        self._mesgul(False, f"Geri alındı → {Path(yol).name}")
        messagebox.showinfo("Geri alındı", f"Orijinal değerlere döndürülmüş dosya:\n\n{yol}\n\n"
                            "'*' ile bastırılan, aralığa indirilen ve [İSİM] olan değerler geri gelmez.\n"
                            "Bu dosya gerçek kişisel veri içerir; işiniz bitince silin.")


if __name__ == "__main__":
    app = Uygulama()
    if len(sys.argv) > 1 and Path(sys.argv[1]).exists():  # dosyayı simgenin üzerine sürükleyip bırakma
        app.after(100, lambda: app.dosya_yukle(Path(sys.argv[1])))
    app.mainloop()
