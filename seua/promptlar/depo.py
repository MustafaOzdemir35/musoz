"""Prompt deposu: prompts/ klasöründeki P00.md, cekirdek.md, P01–P14.md ve JSON şemaları.

Her prompt dosyasının ilk satırları isteğe bağlı bir başlık içerebilir:
    ---
    surum: 2.0
    ---
Başlık yoksa sürüm '0' kabul edilir ve paket önizlemesinde uyarı verilir.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import jsonschema

PROMPT_KLASORU = Path(__file__).resolve().parents[2] / "prompts"
_BASLIK = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)

MODUL_DOSYALARI = {"P00": "P00.md", "CEKIRDEK": "cekirdek.md",
                   **{f"P{i:02d}": f"P{i:02d}.md" for i in range(1, 15)}}


class PromptYok(FileNotFoundError):
    pass


@dataclass(frozen=True)
class Prompt:
    kod: str
    surum: str
    metin: str
    sema: dict | None
    yer_tutucu: bool


class PromptDeposu:
    def __init__(self, klasor: Path = PROMPT_KLASORU):
        self.klasor = Path(klasor)

    def getir(self, kod: str) -> Prompt:
        dosya = self.klasor / MODUL_DOSYALARI[kod]
        if not dosya.exists():
            raise PromptYok(f"{dosya.name} bulunamadı. Prompt setini prompts/ klasörüne ekleyin.")
        ham = dosya.read_text(encoding="utf-8")
        surum, govde = "0", ham
        if m := _BASLIK.match(ham):
            for satir in m.group(1).splitlines():
                if ":" in satir:
                    a, d = satir.split(":", 1)
                    if a.strip() == "surum":
                        surum = d.strip()
            govde = ham[m.end():]
        sema = self.sema(kod)
        return Prompt(kod, surum, govde.strip(), sema, "YER_TUTUCU" in ham)

    def sema(self, kod: str) -> dict | None:
        yol = self.klasor / "semalar" / f"{kod}.schema.json"
        if not yol.exists():
            return None
        sema = json.loads(yol.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(sema)
        return sema
