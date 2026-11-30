"""SEUA giriş noktası. Ağ kilidi her şeyden önce etkinleştirilir (İlke 2)."""
from seua.cekirdek import ag_kilidi

ag_kilidi.etkinlestir()


def main() -> int:
    from seua.arayuz.uygulama import calistir  # arayüz MVP'nin bir sonraki adımında eklenecek
    return calistir()


if __name__ == "__main__":
    raise SystemExit(main())
