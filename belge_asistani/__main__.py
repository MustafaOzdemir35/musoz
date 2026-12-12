"""Kullanım:
    python -m belge_asistani                     # etkileşimli
    python -m belge_asistani "Yıllık izin kaç gün?"
    python -m belge_asistani --klasor D:\\Yonergeler
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from .asistan import MODEL, VARSAYILAN_KLASOR, BelgeAsistani


async def _calistir(args: argparse.Namespace) -> int:
    asistan = BelgeAsistani(Path(args.klasor), args.model)
    for u in asistan.uyarilar:
        print(f"Uyarı: {u}", file=sys.stderr)
    print(f"{len(asistan.dizin.belgeler)} belge, {len(asistan.dizin.maddeler)} bölüm yüklendi "
          f"({asistan.klasor}).", file=sys.stderr)

    if args.soru:
        print(await asistan.sor(" ".join(args.soru)))
        return 0

    print("Sorunuzu yazın. Çıkış: /cikis · Belgeleri yeniden oku: /yenile", file=sys.stderr)
    while True:
        try:
            soru = input("\nSoru> ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if soru in {"/cikis", "/çıkış", "/q"}:
            return 0
        if soru == "/yenile":
            for u in asistan.yenile():
                print(f"Uyarı: {u}", file=sys.stderr)
            print(f"{len(asistan.dizin.belgeler)} belge yüklendi.", file=sys.stderr)
            continue
        try:
            print("\n" + await asistan.sor(soru))
        except Exception as hata:
            print(f"Hata: {hata}", file=sys.stderr)


def main() -> int:
    p = argparse.ArgumentParser(prog="belge_asistani", description="Belgeye dayalı personel asistanı")
    p.add_argument("soru", nargs="*", help="Tek seferlik soru (boşsa etkileşimli mod)")
    p.add_argument("--klasor", default=str(VARSAYILAN_KLASOR), help="Belgelerin bulunduğu klasör")
    p.add_argument("--model", default=MODEL)
    return asyncio.run(_calistir(p.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
