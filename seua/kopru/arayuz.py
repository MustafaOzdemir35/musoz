"""AIBridge: yapay zekâ iletişiminin tek arayüzü (İlke 7).

Tek gerçekleme PanoKoprusu'dur (kopru/pano.py). İleride isteğe bağlı bir API köprüsü bu
arayüzü gerçekleyerek eklenebilir; uygulamanın geri kalanı yalnızca bu arayüze bağlıdır.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from seua.kopru.paket import Paket, PaketIstegi
from seua.kopru.yanit import YanitSonucu


class AIBridge(ABC):
    ad: str = "soyut"

    @abstractmethod
    def paket_hazirla(self, istek: PaketIstegi) -> Paket:
        """Paketi oluşturur ve yerel kalıntı denetiminden geçirir. Hiçbir şey göndermez."""

    @abstractmethod
    def gonder(self, paket: Paket, bolum: int | None = None) -> int:
        """Kullanıcı onayıyla paketi (ya da bir bölümünü) iletir; köprü kaydı kimliğini döner.

        Pano köprüsünde 'iletmek' panoya kopyalamaktır; kullanıcı elle yapıştırır.
        Kalıntı denetimi temiz değilse istisna fırlatmalıdır.
        """

    @abstractmethod
    def yanit_isle(self, paket: Paket, yanit_metni: str, paket_kaydi_id: int | None = None) -> YanitSonucu:
        """Yanıtı ayrıştırır, doğrular, karşılaştırır ve kaydeder."""
