"""İhbar tazminatı (İş K. m.17). Tavansız; gelir ve damga vergisine tabi."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from seua.cekirdek.para import D, tl, yuvarla
from seua.cekirdek.tarih import VARSAYILAN_GUN_SAYIMI, GunSayimi, YilAyGun, tr_tarih, yil_ay_gun
from seua.hesap.parametreler import ParametreDeposu
from seua.hesap.sonuc import HesapSonucu
from seua.hesap.vergi import damga_vergisi, gelir_vergisi, istisna_dus


def ihbar_haftasi(sure: YilAyGun) -> int:
    """m.17: <6 ay 2 hf; 6 ay–1,5 yıl 4 hf; 1,5–3 yıl 6 hf; 3 yıldan fazla 8 hf (sınırlar: K-05)."""
    tam_ay, artan_gun = sure.toplam_ay, sure.gun
    if tam_ay < 6:
        return 2
    if tam_ay < 18 or (tam_ay == 18 and artan_gun == 0):
        return 4
    if tam_ay < 36 or (tam_ay == 36 and artan_gun == 0):
        return 6
    return 8


@dataclass
class IhbarGirdisi:
    giris: date
    cikis: date
    aylik_giydirilmis_brut: Decimal
    gun_sayimi: GunSayimi = VARSAYILAN_GUN_SAYIMI
    girilen_gun: int | None = None          # kullanıcı farklı gün girerse karşılaştırılır
    onceki_kumulatif_gv_matrahi: Decimal = Decimal(0)
    gv_istisnasi: Decimal = Decimal(0)      # asgari ücret GV istisnası (K-06, AÇIK)
    dv_istisnasi: Decimal = Decimal(0)
    olay_tarihi: date | None = None


def ihbar_hesapla(g: IhbarGirdisi, param: ParametreDeposu) -> HesapSonucu:
    s = HesapSonucu("İhbar Tazminatı")
    olay = g.olay_tarihi or g.cikis
    sure = yil_ay_gun(g.giris, g.cikis, g.gun_sayimi)
    hafta = ihbar_haftasi(sure)
    yasal_gun = hafta * 7
    gun = yasal_gun if g.girilen_gun is None else int(g.girilen_gun)
    s.bilgi.update(yil_ay_gun=str(sure), yasal_gun=yasal_gun, kullanilan_gun=gun)
    s.aciklamalar.append(
        f"Hizmet: {tr_tarih(g.giris)} – {tr_tarih(g.cikis)} = {sure} → İş K. m.17'ye göre {hafta} hafta ({yasal_gun} gün)."
    )
    if g.girilen_gun is not None and gun != yasal_gun:
        if gun < yasal_gun:
            s.uyarilar.append(
                f"Girilen ihbar süresi {gun} gün; {sure} hizmet için yasal süre {yasal_gun} gün (İş K. m.17). "
                "Yasal süreden az olamaz."
            )
        else:
            s.uyarilar.append(f"Girilen ihbar süresi ({gun} gün) yasal süreden ({yasal_gun} gün) fazla; sözleşme dayanağını kontrol edin.")

    gunluk = yuvarla(D(g.aylik_giydirilmis_brut) / 30)
    brut = gunluk * gun
    s.aciklamalar.append(f"Günlük giydirilmiş ücret = {tl(g.aylik_giydirilmis_brut)} / 30 = {tl(gunluk)} TL (tavansız).")
    s.aciklamalar.append(f"Brüt ihbar = {tl(gunluk)} × {gun} = {tl(brut)} TL.")

    tarife_p = param.getir("gv_tarifesi_ucret", olay)
    dv_p = param.getir("damga_vergisi_ucret_orani", olay)
    s.kullanilan_parametreler += [f"GV tarifesi – {tarife_p.etiket}", f"Damga oranı {dv_p.deger} – {dv_p.etiket}"]
    gv_ham = gelir_vergisi(brut, g.onceki_kumulatif_gv_matrahi, tarife_p.deger)
    gv = istisna_dus(yuvarla(gv_ham), g.gv_istisnasi)
    dv = istisna_dus(yuvarla(damga_vergisi(brut, dv_p.deger)), g.dv_istisnasi)
    s.aciklamalar.append(
        f"Gelir vergisi: önceki kümülatif matrah {tl(g.onceki_kumulatif_gv_matrahi)} TL üzerinden {tl(gv_ham)} TL"
        + (f"; istisna {tl(g.gv_istisnasi)} TL düşüldü." if g.gv_istisnasi else "; asgari ücret istisnası uygulanmadı.")
    )
    s.ekle("ihbar_gunluk", "Günlük giydirilmiş ücret", gunluk)
    s.ekle("ihbar_gun", "İhbar süresi (gün)", Decimal(gun))
    s.ekle("ihbar_brut", "Brüt ihbar tazminatı", yuvarla(brut))
    s.ekle("ihbar_gv", "Gelir vergisi", gv)
    s.ekle("ihbar_damga", "Damga vergisi", dv)
    s.ekle("ihbar_net", "Net ihbar tazminatı", yuvarla(brut) - gv - dv)
    s.bilgi["yeni_kumulatif_gv_matrahi"] = D(g.onceki_kumulatif_gv_matrahi) + brut
    return s
