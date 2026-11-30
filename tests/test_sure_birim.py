from datetime import date

from seua.sure.motor import SureMotoru
from seua.sure.takvim import TatilTakvimi


def test_tatile_denk_gelen_son_gun_kayar(takvim):
    # 20.08.2026 + 10 gün = 30.08.2026 (Zafer Bayramı, Pazar) → 31.08.2026 Pazartesi
    s, _ = SureMotoru(takvim).olustur("ikale", {"sona_erme": date(2026, 8, 20)})
    sgk = next(x for x in s if x.kural == "sgk_ayrilis")
    assert sgk.son_gun == date(2026, 8, 31) and "kaydırıldı" in sgk.not_


def test_alti_is_gunu(takvim):
    # 13.05.2026 Çarşamba öğrenme; 19 Mayıs tatil, Pazar hariç, Cumartesi iş günü (varsayılan)
    s, _ = SureMotoru(takvim).olustur("isveren_hakli", {"sona_erme": date(2026, 5, 25), "ogrenme": date(2026, 5, 13)})
    alti = next(x for x in s if x.kural == "hakli_fesih_6_is_gunu")
    # 14 Per, 15 Cum, 16 Cmt, 18 Pzt, 20 Çar, 21 Per (17 Pazar, 19 Mayıs tatil)
    assert alti.son_gun == date(2026, 5, 21)


def test_alti_is_gunu_cumartesi_haric(con):
    t = TatilTakvimi(con, cumartesi_is_gunu=False)
    t.baslangic_yukle()
    s, _ = SureMotoru(t).olustur("isveren_hakli", {"sona_erme": date(2026, 6, 1), "ogrenme": date(2026, 5, 13)})
    alti = next(x for x in s if x.kural == "hakli_fesih_6_is_gunu")
    # 14 Per, 15 Cum, 18 Pzt, 20 Çar, 21 Per, 22 Cum (19 Mayıs tatil)
    assert alti.son_gun == date(2026, 5, 22)


def test_ise_iade_yalniz_isveren_feshinde(takvim):
    s, _ = SureMotoru(takvim).olustur("ikale", {"sona_erme": date(2026, 8, 7), "fesih_tebligi": date(2026, 8, 7)})
    assert "ise_iade" not in {x.kural for x in s}
    s, _ = SureMotoru(takvim).olustur("isveren_bildirimli", {"sona_erme": date(2026, 8, 7), "fesih_tebligi": date(2026, 8, 7)})
    assert next(x for x in s if x.kural == "ise_iade").son_gun == date(2026, 9, 7)


def test_savunma_varsayilan_3_is_gunu(takvim):
    m = SureMotoru(takvim)
    # 06.08.2026 Perşembe tebliğ → 07 Cum, 08 Cmt, 10 Pzt (09 Pazar)
    s, _ = m.olustur("isveren_hakli", {"sona_erme": date(2026, 8, 20), "savunma_daveti_tebligi": date(2026, 8, 6)})
    assert next(x for x in s if x.kural == "savunma").son_gun == date(2026, 8, 10)
    s, _ = m.olustur("isveren_hakli", {"sona_erme": date(2026, 8, 20), "savunma_daveti_tebligi": date(2026, 8, 6)},
                     ayarlar={"savunma_suresi_is_gunu": 2})
    assert next(x for x in s if x.kural == "savunma").son_gun == date(2026, 8, 8)


def test_muhsgk_izleyen_ay_26(takvim):
    s, _ = SureMotoru(takvim).olustur("ikale", {"sona_erme": date(2026, 8, 7)},
                                      odeme_tarihleri=[("1. taksit", date(2026, 9, 15))])
    m = next(x for x in s if x.kural == "muhsgk")
    assert m.son_gun == date(2026, 10, 26)


def test_eksik_dini_bayram_uyarisi(takvim):
    assert takvim.eksik_yil_uyarisi(2026) is None
    assert takvim.eksik_yil_uyarisi(2027) is not None
