"""Claude Agent SDK ile belgeye dayalı personel soru-cevap asistanı.

Ajanın yerleşik araçları (Bash, Read, WebSearch ...) kapalıdır; yalnızca bu
dosyadaki üç belge aracını kullanabilir. Böylece cevaplar sadece belgeler
klasöründeki metinlere dayanır.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    create_sdk_mcp_server,
    query,
    tool,
)

from .arama import Dizin
from .okuyucu import klasoru_oku

YANIT_YOK = "Bu konuda belge bulunmuyor, RSUGB'ye başvurun."
VARSAYILAN_KLASOR = Path(__file__).resolve().parent / "belgeler"
MODEL = os.environ.get("BELGE_ASISTANI_MODEL", "claude-opus-5-5")

SISTEM = f"""Sen kurum personelinin sorularını cevaplayan bir belge asistanısın.

KURALLAR
1. Yalnızca araçlarla getirdiğin belge metinlerine dayanarak cevap ver. Genel bilgini,
   mevzuat bilgini veya tahminini kullanma; belgede yazmayan hiçbir şeyi ekleme.
2. Her soruda önce `belgede_ara` aracıyla farklı anahtar sözcükler deneyerek (eş anlamlılar,
   tekil/çoğul, kısaltmalar) en az iki arama yap. Gerekirse `madde_getir` ile maddenin tamamını oku.
3. Cevabın her önemli cümlesi bir belge maddesine dayanmalı. Cevabın sonuna şu biçimde
   dayanak listesi koy (belge adını ve madde numarasını araç çıktısındaki gibi yaz):

   Dayanak:
   - <belge dosya adı>, Madde <no> (s. <sayfa>)

   Sayfa bilgisi yoksa parantezi yazma. Mümkünse ilgili ifadeyi kısa bir alıntıyla ver.
4. Belgelerde sorunun cevabı yoksa ya da cevap belgelerden açıkça çıkarılamıyorsa
   başka hiçbir şey yazmadan yalnızca şu cümleyi yaz:
   {YANIT_YOK}
5. Cevap kısmen varsa yalnızca belgede olan kısmı cevapla ve ayrıca kalan kısım için
   "{YANIT_YOK}" cümlesini ekle.
6. Belgeler arasında çelişki görürsen her iki maddeyi de belirt, kendin karar verme.
7. Türkçe, sade ve kısa yaz.
"""


def _metin(yazi: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": yazi}]}


def araclari_kur(dizin: Dizin):
    @tool("belgeleri_listele", "belgeler klasöründeki belgeleri ve madde sayılarını listeler.", {})
    async def belgeleri_listele(args: dict[str, Any]) -> dict[str, Any]:
        if not dizin.belgeler:
            return _metin("Klasörde okunabilir belge yok.")
        return _metin("\n".join(f"- {b.ad} ({len(b.maddeler)} bölüm)" for b in dizin.belgeler))

    @tool(
        "belgede_ara",
        "Tüm belgelerde anahtar sözcüklerle arama yapar; en ilgili maddeleri belge adı, "
        "madde numarası ve sayfasıyla döndürür. Sorgu kısa anahtar sözcüklerden oluşmalı.",
        {"sorgu": str},
    )
    async def belgede_ara(args: dict[str, Any]) -> dict[str, Any]:
        sonuclar = dizin.ara(str(args.get("sorgu", "")))
        if not sonuclar:
            return _metin("Eşleşen madde bulunamadı. Farklı anahtar sözcüklerle tekrar dene.")
        parcalar = []
        for _, m in sonuclar:
            metin = m.metin if len(m.metin) <= 2000 else m.metin[:2000] + "\n[... devamı için madde_getir]"
            parcalar.append(f"### {m.belge} | {m.etiket}\n{metin}")
        return _metin("\n\n".join(parcalar))

    @tool(
        "madde_getir",
        "Bir belgenin belirli maddesinin tam metnini getirir. belge: dosya adı; madde: madde "
        "numarası (ör. '5', 'Geçici 1', 'Giriş').",
        {"belge": str, "madde": str},
    )
    async def madde_getir(args: dict[str, Any]) -> dict[str, Any]:
        m = dizin.madde_bul(str(args.get("belge", "")), str(args.get("madde", "")))
        if m is None:
            return _metin("Bu belge/madde bulunamadı.")
        return _metin(f"### {m.belge} | {m.etiket}\n{m.metin}")

    return [belgeleri_listele, belgede_ara, madde_getir]


class BelgeAsistani:
    def __init__(self, klasor: Path = VARSAYILAN_KLASOR, model: str = MODEL):
        self.klasor = Path(klasor)
        self.model = model
        self.yenile()

    def yenile(self) -> list[str]:
        belgeler, self.uyarilar = klasoru_oku(self.klasor)
        self.dizin = Dizin(belgeler)
        araclar = araclari_kur(self.dizin)
        self._sunucu = create_sdk_mcp_server(name="belgeler", tools=araclar)
        self._izinli = [f"mcp__belgeler__{a.name}" for a in araclar]
        return self.uyarilar

    def _secenekler(self) -> ClaudeAgentOptions:
        return ClaudeAgentOptions(
            model=self.model,
            system_prompt=SISTEM,
            tools=[],                       # yerleşik araçların hepsi kapalı
            mcp_servers={"belgeler": self._sunucu},
            allowed_tools=self._izinli,
            permission_mode="dontAsk",      # izinli olmayan her araç reddedilir
            setting_sources=[],             # kullanıcı/proje ayarlarını yükleme
            cwd=str(self.klasor),
            max_turns=12,
        )

    def denetle(self, cevap: str) -> str:
        """Cevap hiçbir belgeye atıf yapmıyorsa belgeye dayanmıyordur: sabit cevabı döndür."""
        cevap = cevap.strip()
        if not cevap or YANIT_YOK in cevap:
            return cevap or YANIT_YOK
        if not any(b.ad in cevap for b in self.dizin.belgeler):
            return YANIT_YOK
        return cevap

    async def sor(self, soru: str) -> str:
        if not soru.strip():
            return ""
        if not self.dizin.maddeler:
            return YANIT_YOK
        parcalar: list[str] = []
        sonuc: str | None = None
        async for mesaj in query(prompt=soru, options=self._secenekler()):
            if isinstance(mesaj, AssistantMessage):
                parcalar = [b.text for b in mesaj.content if isinstance(b, TextBlock)] or parcalar
            elif isinstance(mesaj, ResultMessage):
                if mesaj.is_error:
                    raise RuntimeError(f"Ajan hatası: {mesaj.result or mesaj.subtype}")
                sonuc = mesaj.result
        return self.denetle(sonuc if sonuc is not None else "\n".join(parcalar))
