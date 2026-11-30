"""KABUL TESTLERİ – Süre motoru."""
from datetime import date

from seua.sure.motor import SureMotoru


def test_sgk_ve_ibra(takvim):
    sureler, _ = SureMotoru(takvim).olustur("ikale", {"sona_erme": date(2026, 8, 7)})
    s = {x.kural: x for x in sureler}
    assert s["sgk_ayrilis"].son_gun == date(2026, 8, 17)
    assert s["ibra_en_erken"].son_gun == date(2026, 9, 7)
    assert s["ibra_en_erken"].en_erken
