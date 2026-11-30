"""Ağ kilidi (İlke 2). Uygulama açılırken etkinleştirilir; süreç içinde hiçbir ağ bağlantısı açılamaz.

Yalnızca AF_UNIX (yerel süreçler arası) yuvalarına izin verilir; bunlar ağ bağlantısı değildir.
"""
from __future__ import annotations

import socket

_ETKIN = False
_ORIJINAL: dict[str, object] = {}


class AgErisimiEngellendi(RuntimeError):
    pass


def _engelle(*_a, **_k):
    raise AgErisimiEngellendi("SEUA ağ erişimine izin vermez (İlke 2: internet bağlantısı yok).")


def _yerel_mi(sock: socket.socket) -> bool:
    return getattr(socket, "AF_UNIX", None) is not None and sock.family == socket.AF_UNIX


def etkinlestir() -> None:
    global _ETKIN
    if _ETKIN:
        return
    orj_connect = socket.socket.connect
    orj_connect_ex = socket.socket.connect_ex
    orj_sendto = socket.socket.sendto
    _ORIJINAL.update(connect=orj_connect, connect_ex=orj_connect_ex, sendto=orj_sendto,
                     create_connection=socket.create_connection, getaddrinfo=socket.getaddrinfo,
                     gethostbyname=socket.gethostbyname)

    def connect(self, adres):
        if _yerel_mi(self):
            return orj_connect(self, adres)
        _engelle()

    def connect_ex(self, adres):
        if _yerel_mi(self):
            return orj_connect_ex(self, adres)
        _engelle()

    def sendto(self, *a):
        if _yerel_mi(self):
            return orj_sendto(self, *a)
        _engelle()

    socket.socket.connect = connect          # type: ignore[method-assign]
    socket.socket.connect_ex = connect_ex    # type: ignore[method-assign]
    socket.socket.sendto = sendto            # type: ignore[method-assign]
    socket.create_connection = _engelle      # type: ignore[assignment]
    socket.getaddrinfo = _engelle            # type: ignore[assignment]
    socket.gethostbyname = _engelle          # type: ignore[assignment]
    _ETKIN = True


def devre_disi() -> None:
    """Yalnızca testlerde kullanılır."""
    global _ETKIN
    if not _ETKIN:
        return
    socket.socket.connect = _ORIJINAL["connect"]        # type: ignore[method-assign]
    socket.socket.connect_ex = _ORIJINAL["connect_ex"]  # type: ignore[method-assign]
    socket.socket.sendto = _ORIJINAL["sendto"]          # type: ignore[method-assign]
    socket.create_connection = _ORIJINAL["create_connection"]  # type: ignore[assignment]
    socket.getaddrinfo = _ORIJINAL["getaddrinfo"]              # type: ignore[assignment]
    socket.gethostbyname = _ORIJINAL["gethostbyname"]          # type: ignore[assignment]
    _ETKIN = False


def etkin_mi() -> bool:
    return _ETKIN
